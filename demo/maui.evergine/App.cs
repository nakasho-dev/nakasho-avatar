using Microsoft.Maui.Controls;
using Microsoft.Maui.Graphics;

namespace AvatarDemo;

public class App : Application
{
    // 画面が作り直されても動きが変わらないように、アプリ側で持つ
    private readonly MotionPlayer player = new();

    // 端末がダークモードでも、絵の見た目に合わせて明るいまま
    public App() => UserAppTheme = AppTheme.Light;

    protected override Window CreateWindow(IActivationState? activationState) => new(new MainPage(player));
}
