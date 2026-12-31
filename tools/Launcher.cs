using System;
using System.Diagnostics;
using System.IO;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using System.Reflection;
using System.Runtime.InteropServices;
[assembly:AssemblyTitle("一线千寻")]
[assembly:AssemblyProduct("一线千寻")]
[assembly:AssemblyVersion("1.0.1.0")]
internal static class Launcher {
    [DllImport("shell32.dll",CharSet=CharSet.Unicode)]
    static extern int SetCurrentProcessExplicitAppUserModelID(string id);
    [STAThread]
    static int Main(string[] args) {
        var root=AppDomain.CurrentDomain.BaseDirectory;
        try {
            SetCurrentProcessExplicitAppUserModelID("OneThread.Desktop");
            string py=Path.Combine(root,@"components\python\pythonw.exe");
            string script=Path.Combine(root,"qianxun.py");
            if(!File.Exists(py)||!File.Exists(script))throw new FileNotFoundException();
            string cmd="-I -B -X utf8 \""+script+"\"";
            foreach(string arg in args){
                if(!Regex.IsMatch(arg,@"\A--(space=(home|[0-9a-f]{32})|control|models)\z"))return 2;
                cmd+=" "+arg;
            }
            var p=new ProcessStartInfo(py,cmd);
            p.WorkingDirectory=root;
            p.UseShellExecute=false;
            p.CreateNoWindow=true;
            using(var child=Process.Start(p)){
                if(child==null)throw new IOException();
            }
            return 0;
        } catch(Exception) {
            MessageBox.Show("启动组件不完整或无法运行。请重新安装一线千寻，原有用户资料将保留。","一线千寻",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
