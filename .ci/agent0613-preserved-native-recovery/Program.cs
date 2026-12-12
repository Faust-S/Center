using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System;
using System.IO;
using System.Drawing;
using System.Text.RegularExpressions;
using System.Windows.Forms;
internal static class Program {
 [STAThread]
 private static void Main(string[] args) {
  if(args.Length!=3 || !Path.IsPathFullyQualified(args[0]) || !Path.IsPathFullyQualified(args[2]) ||
    !Regex.IsMatch(args[1],@"\Ahttp://127\.0\.0\.1:4174/outer\.html#[a-f0-9]{64}\z")) {Environment.ExitCode=3;return;}
  Application.EnableVisualStyles();
  Application.SetCompatibleTextRenderingDefault(false);
  using var form=new Form {Text="IWXA isolated physical Kernel qualification",ClientSize=new Size(900,680),StartPosition=FormStartPosition.CenterScreen};
  using var view=new WebView2 {Dock=DockStyle.Fill};
  form.Controls.Add(view);
  form.Shown+=async (_,_)=>{
   try {
    var env=await CoreWebView2Environment.CreateAsync(null,args[0]);
    await view.EnsureCoreWebView2Async(env);
    var web=view.CoreWebView2;
    web.Settings.AreDevToolsEnabled=false;
    web.NewWindowRequested+=(_,e)=>{e.Handled=true;};
    web.NavigationStarting+=(_,e)=>{if(!e.Uri.StartsWith("http://127.0.0.1:4174/",StringComparison.Ordinal))e.Cancel=true;};
    web.WebMessageReceived+=(_,e)=>{
      if(e.Source.StartsWith("http://127.0.0.1:4174/",StringComparison.Ordinal)&&e.TryGetWebMessageAsString()=="QA_CLOSE")form.BeginInvoke((Action)(()=>form.Close()));
    };
    // The controller checks this actual browser process has exited before
    // starting a new process on the same disposable physical user profile.
    File.WriteAllText(args[2],web.BrowserProcessId.ToString(System.Globalization.CultureInfo.InvariantCulture));
    web.Navigate(args[1]);
   } catch { Environment.ExitCode=2;form.Close(); }
  };
  Application.Run(form);
 }
}
