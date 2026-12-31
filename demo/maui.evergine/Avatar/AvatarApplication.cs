using System.Collections.Concurrent;
using Evergine.Common.Graphics;
using Evergine.Common.IO;
using Evergine.Framework;
using Evergine.Framework.Services;
using Evergine.Framework.Threading;

namespace AvatarDemo;

public class AvatarApplication : Evergine.Framework.Application
{
    private readonly Func<string, Task<Stream>> openAsset;
    private readonly ConcurrentQueue<Action<AvatarScene>> requests = new();
    private volatile AvatarScene? loaded;
    private AvatarScene? scene;
    private bool ready;
    private volatile bool failed;

    public AvatarApplication(Func<string, Task<Stream>> openAsset)
    {
        this.openAsset = openAsset;
        Container.Register<Clock>();
        Container.Register<TimerFactory>();
        Container.Register<Evergine.Framework.Services.Random>();
        Container.Register<ErrorHandler>();
        Container.Register<ScreenContextManager>();
        Container.Register<GraphicsPresenter>();
        Container.Register<AssetsDirectory>();
        Container.Register<AssetsService>();
        Container.Register<ForegroundTaskSchedulerService>();
        Container.RegisterInstance(new WorkActionScheduler());
    }

    public event Action? Ready;
    public event Action<int>? Finished;
    public event Action<string>? Failed;

    public void Play(Motion motion, int number, bool loops) => requests.Enqueue(scene => scene.Play(motion, number, loops));

    public void Rotate(float dx, float dy) => requests.Enqueue(scene => scene.Rotate(dx, dy));

    public void Zoom(float factor) => requests.Enqueue(scene => scene.Zoom(factor));

    public void ResetView() => requests.Enqueue(scene => scene.ResetView());

    public override void Initialize()
    {
        base.Initialize();
        _ = Load();
    }

    public override void UpdateFrame(TimeSpan gameTime) => Guard(() =>
    {
        if (scene is null && loaded is not null)
        {
            scene = loaded;
            Container.Resolve<ScreenContextManager>().To(new ScreenContext(scene));
        }
        else if (scene is { IsStarted: true })
        {
            while (requests.TryDequeue(out var request)) request(scene);
        }
        // 読み込みの一部もこの中で動くので、読み終わる前から呼ぶ
        // 裏から戻ったときに、動きが一気に進まないようにする
        base.UpdateFrame(TimeSpan.FromSeconds(Math.Clamp(gameTime.TotalSeconds, 0, 0.1)));
    });

    public override void DrawFrame(TimeSpan gameTime) => Guard(() =>
    {
        // 読み込みは別のスレッドで GPU を使うので、終わるまで描かない
        if (scene is null) return;
        base.DrawFrame(gameTime);
        if (ready || !scene.IsStarted) return;
        ready = true;
        Ready?.Invoke();
    });

    private async Task Load()
    {
        try
        {
            var graphics = Container.Resolve<GraphicsContext>();
            var assets = Container.Resolve<AssetsService>();
            var read = await Task.Run(() => AvatarScene.Load(graphics, assets, openAsset));
            read.Finished += number => Finished?.Invoke(number);
            loaded = read;
        }
        catch (Exception e)
        {
            Fail(e);
        }
    }

    private void Guard(Action frame)
    {
        if (failed) return;
        try
        {
            frame();
        }
        catch (Exception e)
        {
            Fail(e);
        }
    }

    private void Fail(Exception e)
    {
        failed = true;
        Failed?.Invoke(e.ToString());
    }
}
