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
        // Android 14 までは、下のバーの色を決めないと黒くなる。15 からは画面の色がそのまま見える
        if (!OperatingSystem.IsAndroidVersionAtLeast(35)) Window.SetNavigationBarColor(Android.Graphics.Color.ParseColor("#DFB97F"));
    }
}
