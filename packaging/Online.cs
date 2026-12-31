// Downloads to a user-selected NEW file. Never starts an executable.
using System;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Web.Script.Serialization;
using System.Collections.Generic;
using System.Windows.Forms;
using Data=System.Collections.Generic.Dictionary<string,object>;
class Online : Form {
    const string Base="https://github.com/xianfeng0623-ux/OneThread/releases/";
    const string Channel="@CHANNEL@";
    Label status=new Label(){Dock=DockStyle.Fill,Text="准备检查签名…",TextAlign=System.Drawing.ContentAlignment.MiddleCenter};
    ProgressBar progress=new ProgressBar(){Dock=DockStyle.Bottom};
    Online(){
        Text="一线千寻 · 标准版下载"; Width=450;Height=145;
        Controls.Add(status);Controls.Add(progress);
        Shown+=async (sender,args)=>{
            string temporary=null;
            try{
                ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
                using(var web=new WebClient(){Proxy=null,UseDefaultCredentials=false}){
                    var parser=new JavaScriptSerializer();
                    var bytes=await web.DownloadDataTaskAsync(Base+(Channel=="stable"?"latest/download/":"download/beta/")+"updates.json");
                    var env=parser.Deserialize<Data>(Encoding.UTF8.GetString(bytes));
                    byte[] body=Convert.FromBase64String((string)env["body"]);
                    using(var key=new RSACryptoServiceProvider(new CspParameters(24))){
                        key.PersistKeyInCsp=false;
                        key.ImportParameters(new RSAParameters(){Modulus=Convert.FromBase64String("@KEY@"),Exponent=new byte[]{1,0,1}});
                        if(!key.VerifyData(body,CryptoConfig.MapNameToOID("SHA256"),Convert.FromBase64String((string)env["signature"])))throw new InvalidDataException();
                    }
                    var m=parser.Deserialize<Data>(Encoding.UTF8.GetString(body));
                    var a=(Data)m["installer"];
                    var v=new Version((string)m["version"]);
                    string name="OneThread-"+v+"-standard-x64.exe";
                    if((string)m["app"]!="OneThread" || (int)m["schema"]!=1 || (string)m["channel"]!=Channel ||
                       v<new Version("@VERSION@") || name!=(string)a["name"])throw new InvalidDataException();
                    using(var dialog=new SaveFileDialog(){FileName=name,Filter="Windows 安装程序|*.exe",Title="选择新的保存位置"}){
                        if(dialog.ShowDialog()!=DialogResult.OK)return;
                        if(File.Exists(dialog.FileName))throw new IOException();
                        temporary=dialog.FileName+"."+Guid.NewGuid().ToString("N")+".part";
                        web.DownloadProgressChanged+=(s,e)=>{progress.Value=Math.Min(100,Math.Max(0,e.ProgressPercentage));};
                        status.Text="已验证发行清单，正在下载 "+v;
                        await web.DownloadFileTaskAsync(Base+"download/"+(Channel=="stable"?"v"+v:"beta")+"/"+name,temporary);
                        status.Text="正在校验安装程序…";
                        using(var sha=SHA256.Create())using(var f=File.OpenRead(temporary)){
                            if(f.Length!=Convert.ToInt64(a["size"]) || BitConverter.ToString(sha.ComputeHash(f)).Replace("-","").ToLowerInvariant()!=(string)a["sha256"])throw new InvalidDataException();
                        }
                        File.Move(temporary,dialog.FileName);
                        MessageBox.Show("校验通过。请手动打开保存的安装程序。","一线千寻");
                    }
                }
            }catch{MessageBox.Show("请检查网络、签名及保存位置。请勿覆盖已有文件。","未能保存安装程序");}
            finally{if(temporary!=null && File.Exists(temporary))File.Delete(temporary);Close();}
        };
    }
    [STAThread] static void Main(){Application.EnableVisualStyles();Application.Run(new Online());}
}
