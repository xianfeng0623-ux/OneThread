// This process runs outside the app so a loaded python DLL never gets overwritten.
using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Windows.Forms;
class Switch {
    static bool Probe(string root) {
        var exe=Path.Combine(root,@"components\python\python.exe");
        var p=new ProcessStartInfo(exe,"-I -B -X utf8 update_probe.py");
        p.WorkingDirectory=root;p.UseShellExecute=false;p.CreateNoWindow=true;
        using(var child=Process.Start(p)){
            if (!child.WaitForExit(75000)){child.Kill();return false;}
            return child.ExitCode==0;
        }
    }
    static int Main(string[] args){
        if(args.Length!=2)return 1;
        string root=Path.GetFullPath(args[0]), next=root+".next", old=root+".previous";
        bool moved=false;
        try {
            try{using(var host=Process.GetProcessById(int.Parse(args[1]))) if(!host.WaitForExit(90000))throw new IOException();}
            catch(ArgumentException){}
            if(!File.Exists(Path.Combine(root,".onethread-install"))||!File.Exists(Path.Combine(next,"installed.json"))||!Probe(next))throw new IOException();
            for(int i=0;;i++){
                try{Directory.Move(root,old);moved=true;break;}
                catch(IOException){if(i==9)throw;Thread.Sleep(750);}
            }
            Directory.Move(next,root);
            if(!Probe(root))throw new IOException();
        }catch{
            if(moved){
                if(Directory.Exists(root))Directory.Move(root,next);
                Directory.Move(old,root);
            }
            MessageBox.Show("更新未完成，原版本已保留。请退出其他知识空间再试。","一线千寻");
            return 2;
        }
        Process.Start(new ProcessStartInfo(Path.Combine(root,"一线千寻.exe")){WorkingDirectory=root});
        return 0;
    }
}
