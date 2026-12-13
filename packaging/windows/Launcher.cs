// Win32 GUI entry point for the app-private CPython distribution.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Reflection;

[assembly: AssemblyTitle("Sync Listening Player")]
[assembly: AssemblyProduct("Sync Listening Player")]
[assembly: AssemblyVersion("1.0.2.0")]

internal static class Player {
    [STAThread]
    static int Main(string[] args) {
        string home = AppDomain.CurrentDomain.BaseDirectory;
        bool check = args.Length == 1 && args[0] == "--smoke-test";
        string python = Path.Combine(home, "runtime", "pythonw.exe");
        string script = Path.Combine(home, "desktop_app.py");
        string log = Path.Combine(home, "server.log");
        try {
            if (!File.Exists(python) || !File.Exists(script))
                throw new FileNotFoundException("The installation is incomplete. Please reinstall Sync Listening Player.");
            var start = new ProcessStartInfo(python);
            start.WorkingDirectory = home;
            start.Arguments = "-I -B -X utf8 \"" + script + "\"" + (check ? " --smoke-test --port 0" : "");
            start.CreateNoWindow = true;
            start.UseShellExecute = false;
            var env = start.EnvironmentVariables;
            env.Remove("PYTHONHOME");
            env.Remove("PYTHONPATH");
            env["LISTENING_ASR_PYTHON"] = Path.Combine(home, "runtime", "python.exe");
            env["PYTHONDONTWRITEBYTECODE"] = "1";
            env["HF_HUB_OFFLINE"] = "1";
            env["TRANSFORMERS_OFFLINE"] = "1";
            env["HF_HUB_DISABLE_TELEMETRY"] = "1";
            env["TOKENIZERS_PARALLELISM"] = "false";
            env["OMP_NUM_THREADS"] = Math.Max(1, Math.Min(6, Environment.ProcessorCount / 2)).ToString();
            using (Process child = Process.Start(start)) {
                child.WaitForExit();
                if (child.ExitCode != 0 && !check)
                    MessageBox.Show("无法启动播放器。请重新安装或查看日志：\n" + log,
                                    "同步精听播放器", MessageBoxButtons.OK, MessageBoxIcon.Error);
                return child.ExitCode;
            }
        } catch (Exception e) {
            if (!check) MessageBox.Show(e.Message, "同步精听播放器", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
