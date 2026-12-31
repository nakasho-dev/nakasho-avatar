using CoreGraphics;
using Evergine.Common.Graphics;
using Evergine.iOS;
using Evergine.Metal;
using Foundation;
using Microsoft.Maui.Graphics;
using Microsoft.Maui.Handlers;
using UIKit;

namespace AvatarDemo;

public class EvergineViewHandler() : ViewHandler<EvergineView, UIView>(ViewMapper)
{
    private Controller? controller;
    private IOSWindowsSystem? windowsSystem;
    private EvergineRenderer? renderer;
    private NSObject? background;
    private NSObject? foreground;

    // 大きさは置き場所で決まるので、中身には聞かない
    public override Size GetDesiredSize(double widthConstraint, double heightConstraint) => Size.Zero;

    protected override UIView CreatePlatformView()
    {
        controller = new Controller();
        windowsSystem = new IOSWindowsSystem(controller);
        var view = controller.View!;
        view.MultipleTouchEnabled = true;
        return view;
    }

    protected override void ConnectHandler(UIView platformView)
    {
        base.ConnectHandler(platformView);
        var application = VirtualView.Application;
        var surface = (IOSSurface)windowsSystem!.CreateSurface();
        application.Container.RegisterInstance(windowsSystem);
        controller!.Gestures = new TouchGestures(application);
        var drawing = renderer = new EvergineRenderer(VirtualView, () => new MTLGraphicsContext(), PixelFormat.B8G8R8A8_UNorm, Prepare);

        uint width = 0, height = 0;
        // コマは Evergine の画面の更新に合わせて呼ばれる
        windowsSystem.Run(() => { }, () =>
        {
            if (platformView.Window is null) return;
            if (surface.Width != width || surface.Height != height)
            {
                (width, height) = (surface.Width, surface.Height);
                drawing.SetSurface(surface, surface.SurfaceInfo, width, height);
            }
            drawing.Frame();
        });

        // 裏に回っている間は描かない
        background = NSNotificationCenter.DefaultCenter.AddObserver(UIApplication.DidEnterBackgroundNotification, _ => Pause(true));
        foreground = NSNotificationCenter.DefaultCenter.AddObserver(UIApplication.WillEnterForegroundNotification, _ => Pause(false));
    }

    protected override void DisconnectHandler(UIView platformView)
    {
        background?.Dispose();
        foreground?.Dispose();
        controller?.Timer?.Invalidate();
        renderer?.Dispose();
        windowsSystem?.Dispose();
        base.DisconnectHandler(platformView);
    }

    // Evergine が作る層は、絵を写しこめず、大きさも画素の数になっていない
    private static void Prepare(SwapChain swapChain, uint width, uint height)
    {
        var layer = ((MTLSwapChain)swapChain).MetalLayer;
        layer.FramebufferOnly = false;
        layer.DrawableSize = new CGSize(width, height);
    }

    private void Pause(bool paused)
    {
        if (controller?.Timer is { } timer) timer.Paused = paused;
    }

    private sealed class Controller : EvergineViewController
    {
        public TouchGestures? Gestures { get; set; }

        public override void TouchesBegan(NSSet touches, UIEvent? evt) => Each(touches, (t, at) => Gestures?.Down(t.Handle, at));

        public override void TouchesMoved(NSSet touches, UIEvent? evt) => Each(touches, (t, at) => Gestures?.Move(t.Handle, at));

        public override void TouchesEnded(NSSet touches, UIEvent? evt) =>
            Each(touches, (t, at) => Gestures?.Up(t.Handle, at, TimeSpan.FromSeconds(t.Timestamp)));

        public override void TouchesCancelled(NSSet touches, UIEvent? evt) => Gestures?.Cancel();

        private void Each(NSSet touches, Action<UITouch, Point> action)
        {
            foreach (var touch in touches.ToArray<UITouch>())
            {
                var at = touch.LocationInView(View);
                action(touch, new Point(at.X, at.Y));
            }
        }
    }
}
