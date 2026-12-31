using Android.App;
using Android.Content.PM;
using Android.OS;
using AndroidX.Core.View;

namespace AvatarDemo;

// ConfigurationChanges に並べた変化(回転など)では、画面を作り直さない
[Activity(Theme = "@style/Maui.SplashTheme", MainLauncher = true, LaunchMode = LaunchMode.SingleTop, ConfigurationChanges = ConfigChanges.ScreenSize | ConfigChanges.Orientation | ConfigChanges.UiMode | ConfigChanges.ScreenLayout | ConfigChanges.SmallestScreenSize | ConfigChanges.Density)]
public class MainActivity : MauiAppCompatActivity
{
    protected override void OnCreate(Bundle? savedInstanceState)
    {
        base.OnCreate(savedInstanceState);
        // 紙の色の上でも見えるように、上下のバーの印は暗い色
        var bars = WindowCompat.GetInsetsController(Window!, Window!.DecorView)!;
        bars.AppearanceLightStatusBars = true;
        bars.AppearanceLightNavigationBars = true;
        // 下のバーも紙の色にする。Android 15 からは画面の色が透けて見えるので、重なる白い膜だけを止める
        if (OperatingSystem.IsAndroidVersionAtLeast(35)) Window.NavigationBarContrastEnforced = false;
        else Window.SetNavigationBarColor(Android.Graphics.Color.ParseColor("#DFB97F"));
    }
}
