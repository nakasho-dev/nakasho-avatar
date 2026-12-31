using Microsoft.Maui.Controls.Hosting;

namespace AvatarDemo;

public static class MauiProgram
{
    public static MauiApp CreateMauiApp() => MauiApp.CreateBuilder()
        .UseMauiApp<App>()
        // 中身は Platforms の下の EvergineViewHandler
        .ConfigureMauiHandlers(handlers => handlers.AddHandler<EvergineView, EvergineViewHandler>())
        .Build();
}
