using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace Luuke42Play
{
    internal static class Program
    {
        private static readonly Dictionary<string, string> MimeTypes = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            { ".html", "text/html; charset=utf-8" },
            { ".htm",  "text/html; charset=utf-8" },
            { ".js",   "application/javascript; charset=utf-8" },
            { ".mjs",  "application/javascript; charset=utf-8" },
            { ".css",  "text/css; charset=utf-8" },
            { ".json", "application/json; charset=utf-8" },
            { ".glb",  "model/gltf-binary" },
            { ".gltf", "model/gltf+json" },
            { ".obj",  "text/plain; charset=utf-8" },
            { ".png",  "image/png" },
            { ".jpg",  "image/jpeg" },
            { ".jpeg", "image/jpeg" },
            { ".webp", "image/webp" },
            { ".svg",  "image/svg+xml" },
            { ".ico",  "image/x-icon" },
            { ".woff2","font/woff2" },
            { ".wasm", "application/wasm" }
        };

        private static HttpListener _listener;
        private static string _contentRoot;
        private static volatile bool _running = true;

        [STAThread]
        private static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _contentRoot = ResolveContentRoot();
            if (string.IsNullOrEmpty(_contentRoot))
            {
                MessageBox.Show(
                    "Could not locate the 'play/index.html' game folder next to Luuke42Play.exe.\nPlease extract the full zip archive before launching.",
                    "Luuke42 Play",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return;
            }

            int port = FindFreePort();
            string baseUrl = "http://127.0.0.1:" + port + "/";
            string gameUrl = baseUrl + "play/index.html";

            try
            {
                _listener = new HttpListener();
                _listener.Prefixes.Add(baseUrl);
                _listener.Start();
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "Failed to start local game asset server on " + baseUrl + ":\n" + ex.Message,
                    "Luuke42 Play",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return;
            }

            Thread serverThread = new Thread(ServerLoop) { IsBackground = true, Name = "AssetServer" };
            serverThread.Start();

            string browserExe = FindChromiumBrowser();
            if (!string.IsNullOrEmpty(browserExe))
            {
                string profileDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "Luuke42Play",
                    "Profile"
                );
                Directory.CreateDirectory(profileDir);

                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = browserExe,
                    Arguments = string.Format(
                        "--app=\"{0}\" --user-data-dir=\"{1}\" --window-size=1600,900 --no-first-run --no-default-browser-check --disable-features=msEdgeSidebarV2",
                        gameUrl,
                        profileDir
                    ),
                    UseShellExecute = false
                };

                try
                {
                    using (Process proc = Process.Start(psi))
                    {
                        if (proc != null)
                        {
                            proc.WaitForExit();
                        }
                    }
                }
                catch
                {
                    LaunchFallbackWithTray(gameUrl);
                }
            }
            else
            {
                LaunchFallbackWithTray(gameUrl);
            }

            StopServer();
        }

        private static void LaunchFallbackWithTray(string gameUrl)
        {
            try
            {
                Process.Start(new ProcessStartInfo { FileName = gameUrl, UseShellExecute = true });
            }
            catch { }

            using (NotifyIcon tray = new NotifyIcon())
            {
                tray.Icon = SystemIcons.Application;
                tray.Text = "Luuke42 Play (Local Server Running)";
                ContextMenu menu = new ContextMenu();
                menu.MenuItems.Add("Open Luuke42 Play", (s, e) =>
                {
                    try { Process.Start(new ProcessStartInfo { FileName = gameUrl, UseShellExecute = true }); } catch { }
                });
                menu.MenuItems.Add("Quit Server", (s, e) => Application.Exit());
                tray.ContextMenu = menu;
                tray.Visible = true;
                Application.Run();
                tray.Visible = false;
            }
        }

        private static string ResolveContentRoot()
        {
            string exeDir = AppDomain.CurrentDomain.BaseDirectory;
            string[] candidates = new[]
            {
                exeDir,
                Path.GetFullPath(Path.Combine(exeDir, "app")),
                Path.GetFullPath(Path.Combine(exeDir, "..")),
                Path.GetFullPath(Path.Combine(exeDir, "..", ".."))
            };
            foreach (string dir in candidates)
            {
                if (File.Exists(Path.Combine(dir, "play", "index.html")))
                {
                    return Path.GetFullPath(dir);
                }
            }
            return null;
        }

        private static string FindChromiumBrowser()
        {
            string pf86 = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86);
            string pf64 = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string[] candidates = new[]
            {
                Path.Combine(pf86, "Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine(pf64, "Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine(pf64, "Google", "Chrome", "Application", "chrome.exe"),
                Path.Combine(pf86, "Google", "Chrome", "Application", "chrome.exe"),
                Path.Combine(local, "Google", "Chrome", "Application", "chrome.exe"),
                Path.Combine(pf64, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
                Path.Combine(local, "BraveSoftware", "Brave-Browser", "Application", "brave.exe")
            };
            foreach (string path in candidates)
            {
                if (File.Exists(path)) return path;
            }
            return null;
        }

        private static int FindFreePort()
        {
            TcpListener tl = new TcpListener(IPAddress.Loopback, 0);
            tl.Start();
            int port = ((IPEndPoint)tl.LocalEndpoint).Port;
            tl.Stop();
            return port;
        }

        private static void ServerLoop()
        {
            while (_running && _listener != null && _listener.IsListening)
            {
                try
                {
                    HttpListenerContext ctx = _listener.GetContext();
                    ThreadPool.QueueUserWorkItem(HandleRequest, ctx);
                }
                catch
                {
                    if (!_running) break;
                }
            }
        }

        private static void HandleRequest(object state)
        {
            HttpListenerContext ctx = (HttpListenerContext)state;
            try
            {
                string rawPath = Uri.UnescapeDataString(ctx.Request.Url.AbsolutePath ?? "/");
                if (rawPath == "/" || string.IsNullOrEmpty(rawPath)) rawPath = "/play/index.html";
                string rel = rawPath.TrimStart('/').Replace('/', Path.DirectorySeparatorChar);
                string fullPath = Path.GetFullPath(Path.Combine(_contentRoot, rel));

                // Strict path traversal protection
                string rootWithSep = _contentRoot.EndsWith(Path.DirectorySeparatorChar.ToString())
                    ? _contentRoot
                    : _contentRoot + Path.DirectorySeparatorChar;
                if (!fullPath.StartsWith(rootWithSep, StringComparison.OrdinalIgnoreCase) &&
                    !string.Equals(fullPath, _contentRoot, StringComparison.OrdinalIgnoreCase))
                {
                    ctx.Response.StatusCode = 403;
                    ctx.Response.Close();
                    return;
                }

                if (Directory.Exists(fullPath))
                {
                    fullPath = Path.Combine(fullPath, "index.html");
                }

                if (!File.Exists(fullPath))
                {
                    ctx.Response.StatusCode = 404;
                    byte[] msg = Encoding.UTF8.GetBytes("404 Not Found");
                    ctx.Response.ContentLength64 = msg.Length;
                    ctx.Response.OutputStream.Write(msg, 0, msg.Length);
                    ctx.Response.Close();
                    return;
                }

                string ext = Path.GetExtension(fullPath);
                string mime;
                if (!MimeTypes.TryGetValue(ext, out mime)) mime = "application/octet-stream";

                ctx.Response.ContentType = mime;
                if (ext.Equals(".html", StringComparison.OrdinalIgnoreCase) || ext.Equals(".json", StringComparison.OrdinalIgnoreCase))
                {
                    ctx.Response.AddHeader("Cache-Control", "no-store");
                }
                else
                {
                    ctx.Response.AddHeader("Cache-Control", "public, max-age=3600");
                }

                FileInfo fi = new FileInfo(fullPath);
                ctx.Response.ContentLength64 = fi.Length;
                using (FileStream fs = File.OpenRead(fullPath))
                {
                    fs.CopyTo(ctx.Response.OutputStream);
                }
                ctx.Response.OutputStream.Flush();
                ctx.Response.Close();
            }
            catch
            {
                try { ctx.Response.Abort(); } catch { }
            }
        }

        private static void StopServer()
        {
            _running = false;
            try
            {
                if (_listener != null)
                {
                    _listener.Stop();
                    _listener.Close();
                }
            }
            catch { }
        }
    }
}
