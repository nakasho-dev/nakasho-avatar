using Microsoft.Maui.Controls;
using Microsoft.Maui.Graphics;

namespace AvatarDemo;

// ねずみの立体表示。描くのは Evergine で、場面は Avatar の下にある
public class MouseView : Grid
{
    private static readonly Color Paper = Color.FromArgb("#DFB97F");
    private const string Failed = "ねずみを表示できませんでした";

    private readonly MotionPlayer player;
    private readonly AvatarApplication application = new(OpenAsset);
    private readonly Label status = new()
    {
        Text = "読みこみ中",
        TextColor = Color.FromArgb("#17110C"),
        HorizontalTextAlignment = TextAlignment.Center,
        HorizontalOptions = LayoutOptions.Center,
        VerticalOptions = LayoutOptions.Center,
    };
    // 最初の絵が出るまで、まだ黒い画面を紙の色で隠す
    private readonly Grid cover = new() { BackgroundColor = Paper };
    private bool ready;
    private Play? shown;

    public MouseView(MotionPlayer player)
    {
        this.player = player;
        // 描く側のスレッドで届くことがあるので、画面のスレッドに移す
        application.Ready += () => Dispatcher.Dispatch(OnReady);
        application.Finished += number => Dispatcher.Dispatch(() => OnFinished(number));
        application.Failed += detail => Dispatcher.Dispatch(() => OnFailed(detail));
        var view = new EvergineView(application);
        view.Failed += OnFailed;
        Window? window = null;
        Loaded += (_, _) =>
        {
            // 画面(Activity)が壊れるときはハンドラーが外されないので、自分で外して GPU の物を片づける
            if (window is null && (window = Window) is not null)
                window.Destroying += (_, _) => view.Handler?.DisconnectHandler();
            player.Changed += Show;
            Show();
        };
        Unloaded += (_, _) => player.Changed -= Show;
        cover.Add(status);
        Children.Add(view);
        Children.Add(cover);
    }

    // 途中に戻れないストリーム(Android)があるので、メモリに写して渡す
    private static async Task<Stream> OpenAsset(string name)
    {
        using var asset = await FileSystem.OpenAppPackageFileAsync(name);
        var copy = new MemoryStream();
        await asset.CopyToAsync(copy);
        copy.Position = 0;
        return copy;
    }

    private void OnReady()
    {
        ready = true;
        shown = null;
        cover.IsVisible = false;
        Show();
    }

    private void OnFinished(int number)
    {
        if (shown is not null && number == shown.Number) player.Finished(shown);
    }

    private void OnFailed(string detail)
    {
        Console.WriteLine($"MouseView: {detail}");
        status.Text = Failed;
        cover.IsVisible = true;
    }

    // 準備前は何もしない。Ready が届いたときに、そのときの動きを送る
    private void Show()
    {
        if (!ready || shown == player.Play) return;
        shown = player.Play;
        application.Play(shown.Motion, shown.Number, shown.Motion.Loops());
    }
}
