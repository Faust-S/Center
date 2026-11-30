using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;

internal static class Program {
 [STAThread]
 private static void Main(string[] args) {
  if(args.Length!=1 || !Path.IsPathFullyQualified(args[0])) return;
  Application.EnableVisualStyles();
  Application.SetCompatibleTextRenderingDefault(false);
  using var form=new Form {Text="IWXA QA Original Editor",ClientSize=new Size(900,680),StartPosition=FormStartPosition.CenterScreen};
  using var view=new WebView2 {Dock=DockStyle.Fill};
  form.Controls.Add(view);
  form.Shown+=async (_,_)=>{
   try {
    var env=await CoreWebView2Environment.CreateAsync(null,args[0]);
    await view.EnsureCoreWebView2Async(env);
    view.CoreWebView2.Settings.AreDevToolsEnabled=false;
    view.CoreWebView2.Navigate("http://127.0.0.1:4174/outer.html");
   } catch { Environment.Exit(2); }
  };
  Application.Run(form);
 }
}
