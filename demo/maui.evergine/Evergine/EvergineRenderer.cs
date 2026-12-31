using System.Diagnostics;
using Evergine.Common.Graphics;
using Evergine.Framework.Services;
using Display = Evergine.Framework.Graphics.Display;
using Surface = Evergine.Common.Graphics.Surface;

namespace AvatarDemo;

// Android と iOS で共通の描画の準備と1コマの処理。画面の準備と呼ぶ間隔は各ハンドラーが持つ。
// 画面の描画先にカメラが直接描くと Evergine の中で落ちる(Android で確認)ので、
// いったん画面外の描画先(MSAA x4)に描いて、画面へ写す
internal sealed class EvergineRenderer : IDisposable
{
    private const PixelFormat DepthFormat = PixelFormat.D32_Float;

    private readonly EvergineView view;
    private readonly Func<GraphicsContext> createGraphics;
    private readonly PixelFormat colorFormat;
    private readonly Action<SwapChain, uint, uint>? prepare;
    private readonly Stopwatch clock = new();
    // 画面を作り直しても使い回す。GPU ごと作り直すと、Evergine に残った古い物のせいでねずみが黒くなる
    private static GraphicsContext? graphics;
    private SwapChain? swapChain;
    private Display? display;
    private FrameBuffer? frameBuffer;
    private bool ready;
    private bool failed;

    // prepare は、画面を作ったあとと大きさを変えたあとに、OS ごとの設定をするところ
    public EvergineRenderer(EvergineView view, Func<GraphicsContext> createGraphics, PixelFormat colorFormat,
        Action<SwapChain, uint, uint>? prepare = null)
    {
        this.view = view;
        this.createGraphics = createGraphics;
        this.colorFormat = colorFormat;
        this.prepare = prepare;
        // 読み込みが終わるまでは別のスレッドが GPU を使うので、画面へは写さない
        Application.Ready += () => ready = true;
    }

    private AvatarApplication Application => view.Application;

    // 描く先ができたとき、作り直されたとき、大きさが変わったときに呼ぶ
    public void SetSurface(Surface surface, SurfaceInfo info, uint width, uint height)
    {
        if (failed || width == 0 || height == 0) return;
        try
        {
            if (swapChain is null)
            {
                Start(surface, info, width, height);
                return;
            }
            // 大きさだけが変わったときも、これがないと Vulkan の画面は古い大きさのまま
            swapChain.RefreshSurfaceInfo(info);
            swapChain.ResizeSwapChain(width, height);
            prepare?.Invoke(swapChain, width, height);
            var old = frameBuffer;
            frameBuffer = CreateFrameBuffer(width, height);
            display!.UpdateFrameBuffer(frameBuffer);
            old?.Dispose();
        }
        catch (Exception e)
        {
            Fail(e);
        }
    }

    public void Frame()
    {
        if (failed || swapChain is null) return;
        try
        {
            var elapsed = clock.Elapsed;
            clock.Restart();
            Application.UpdateFrame(elapsed);
            Application.DrawFrame(elapsed);
            if (ready) Present();
        }
        catch (Exception e)
        {
            Fail(e);
        }
    }

    public void Dispose()
    {
        failed = true;
        // Application の片づけは Evergine の中で例外になることがあるので、1つずつ片づける
        Try(Application.Dispose);
        Try(() => frameBuffer?.Dispose());
        Try(() => swapChain?.Dispose());
        swapChain = null;

        static void Try(Action dispose)
        {
            try
            {
                dispose();
            }
            catch (Exception e)
            {
                Console.WriteLine($"EvergineRenderer: {e}");
            }
        }
    }

    private void Start(Surface surface, SurfaceInfo info, uint width, uint height)
    {
        if (graphics is null)
        {
            var created = createGraphics();
            created.CreateDevice();
            graphics = created;
        }
        swapChain = graphics.CreateSwapChain(new SwapChainDescription
        {
            SurfaceInfo = info,
            Width = width,
            Height = height,
            ColorTargetFormat = colorFormat,
            ColorTargetFlags = TextureFlags.RenderTarget | TextureFlags.ShaderResource,
            DepthStencilTargetFormat = DepthFormat,
            DepthStencilTargetFlags = TextureFlags.DepthStencil,
            SampleCount = TextureSampleCount.None,
            IsWindowed = true,
            RefreshRate = 60,
        });
        swapChain.VerticalSync = true;
        prepare?.Invoke(swapChain, width, height);
        frameBuffer = CreateFrameBuffer(width, height);
        display = new Display(surface, frameBuffer);

        Application.Container.RegisterInstance(graphics);
        Application.Container.Resolve<GraphicsPresenter>().AddDisplay("DefaultDisplay", display);
        Application.Initialize();
        clock.Start();
    }

    // 4倍の MSAA で描いて、1倍の絵にまとめる
    private FrameBuffer CreateFrameBuffer(uint width, uint height)
    {
        var smooth = CreateTexture(colorFormat, TextureFlags.RenderTarget, TextureSampleCount.Count4);
        var resolved = CreateTexture(colorFormat, TextureFlags.RenderTarget | TextureFlags.ShaderResource, TextureSampleCount.None);
        var depth = CreateTexture(DepthFormat, TextureFlags.DepthStencil, TextureSampleCount.Count4);
        return graphics!.Factory.CreateFrameBuffer(
            new FrameBufferAttachment(depth, 0, 1), [new FrameBufferAttachment(smooth, 0, 1, resolved, 0)], true);

        Texture CreateTexture(PixelFormat format, TextureFlags flags, TextureSampleCount samples)
        {
            var description = TextureDescription.CreateTexture2DDescription(width, height, format);
            description.Flags = flags;
            description.SampleCount = samples;
            return graphics!.Factory.CreateTexture(ref description);
        }
    }

    private void Present()
    {
        var queue = Application.Container.Resolve<GraphicsPresenter>().GraphicsCommandQueue;
        swapChain!.InitFrame();
        var commands = queue.CommandBuffer();
        commands.Begin();
        var (drawn, screen) = (frameBuffer!.ColorTargets[0].ResolvedTexture, swapChain.GetCurrentFramebufferTexture());
        // Metal では Blit を呼んでも何も写らない
        if (graphics!.BackendType == GraphicsBackend.Metal) commands.CopyTextureDataTo(drawn, screen);
        else commands.Blit(drawn, screen);
        commands.End();
        commands.Commit();
        queue.Submit();
        queue.WaitIdle();
        swapChain.Present();
    }

    private void Fail(Exception e)
    {
        failed = true;
        view.Fail(e.ToString());
    }
}
