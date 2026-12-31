namespace AvatarDemo;

// ねずみの立体表示。中身は Resources/Raw/avatar の three.js のページ。
// C# からは play(名前, 番号, くり返すか) を呼び、ページからは ready / finished:番号 / error:内容 が届く
public class MouseView : Grid
{
    private static readonly Color Paper = Color.FromArgb("#DFB97F");

#if ANDROID
    // Chrome 94 より古い Web ビューは three.js を読めないので、必要な版を案内する
    private const string Failed = "ねずみを表示できませんでした\nAndroid System WebView 94 以降が必要です";
#else
    private const string Failed = "ねずみを表示できませんでした";
#endif

    private readonly MotionPlayer player;
    private readonly HybridWebView web = new() { HybridRoot = "avatar", BackgroundColor = Paper };
    private readonly Label status = new()
    {
        Text = "読みこみ中",
        TextColor = Color.FromArgb("#17110C"),
        HorizontalTextAlignment = TextAlignment.Center,
        HorizontalOptions = LayoutOptions.Center,
        VerticalOptions = LayoutOptions.Center,
    };
    private bool ready;
    private Play? shown;

    public MouseView(MotionPlayer player)
    {
        this.player = player;
        // Android では裏のスレッドで届くので、画面のスレッドに移す
        web.RawMessageReceived += (_, e) => Dispatcher.Dispatch(() => Receive(e.Message ?? ""));
        web.WebViewInitialized += (_, e) => Setup(e.PlatformArgs?.Sender);
        Loaded += (_, _) =>
        {
            player.Changed += Show;
            Show();
        };
        Unloaded += (_, _) => player.Changed -= Show;
        Children.Add(web);
        Children.Add(status);
    }

    private void Receive(string message)
    {
        switch (message.Split(':', 2))
        {
            case ["ready"]:
                ready = true;
                shown = null;
                status.IsVisible = false;
                Show();
                break;
            case ["finished", var number] when shown is not null && number == $"{shown.Number}":
                player.Finished(shown);
                break;
            case ["error", var detail]:
                Console.WriteLine($"MouseView: {detail}");
                status.Text = Failed;
                status.IsVisible = true;
                break;
        }
    }

    // ページの準備前は何もしない。ready が届いたときに、そのときの動きを送る
    private void Show()
    {
        if (!ready || shown == player.Play) return;
        shown = player.Play;
        var loops = shown.Motion.Loops() ? "true" : "false";
        _ = web.EvaluateJavaScriptAsync($"play('{shown.Motion}', {shown.Number}, {loops})");
    }

    // ページがスクロールしたり、読みこみ中に白く光ったりしないようにする
    private static void Setup(object? platformView)
    {
#if ANDROID
        if (platformView is Android.Webkit.WebView view)
        {
            view.SetBackgroundColor(Android.Graphics.Color.ParseColor(Paper.ToArgbHex()));
            view.OverScrollMode = Android.Views.OverScrollMode.Never;
            view.VerticalScrollBarEnabled = false;
            view.HorizontalScrollBarEnabled = false;
            view.Settings.SetSupportZoom(false);
        }
#elif IOS
        if (platformView is WebKit.WKWebView view)
        {
            var paper = UIKit.UIColor.FromRGB(0xDF, 0xB9, 0x7F);
            view.Opaque = false;
            view.BackgroundColor = paper;
            view.ScrollView.BackgroundColor = paper;
            view.ScrollView.ScrollEnabled = false;
            view.ScrollView.Bounces = false;
            view.AllowsLinkPreview = false;
        }
#endif
    }
}
