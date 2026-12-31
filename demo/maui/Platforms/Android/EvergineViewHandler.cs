using System.Diagnostics;
using Android.Content;
using Android.OS;
using Android.Views;
using Evergine.Android;
using Evergine.Common.Graphics;
using Evergine.Vulkan;
using Microsoft.Maui.Graphics;
using Microsoft.Maui.Handlers;

namespace AvatarDemo;

public class EvergineViewHandler() : ViewHandler<EvergineView, AndroidSurfaceView>(ViewMapper)
{
    private AndroidWindowsSystem? windowsSystem;
    private AndroidSurface? surface;
    private Screen? screen;

    // 大きさは置き場所で決まるので、中身には聞かない
    public override Size GetDesiredSize(double widthConstraint, double heightConstraint) => Size.Zero;

    protected override AndroidSurfaceView CreatePlatformView()
    {
        windowsSystem = new AndroidWindowsSystem(Context);
        // 画面のスレッドで描く。コマを進めるのは下の Screen
        surface = (AndroidSurface)windowsSystem.CreateSurface(true);
        return surface.NativeSurface;
    }

    protected override void ConnectHandler(AndroidSurfaceView platformView)
    {
        base.ConnectHandler(platformView);
        VirtualView.Application.Container.RegisterInstance(windowsSystem!);
        var renderer = new EvergineRenderer(VirtualView, () => new VKGraphicsContext(), PixelFormat.R8G8B8A8_UNorm);
        screen = new Screen(platformView, surface!, renderer, new TouchGestures(VirtualView.Application));
        // Evergine の受け取りより後に登録するので、呼ばれるときには SurfaceInfo が新しい
        platformView.Holder!.AddCallback(screen);
        platformView.SetOnTouchListener(screen);
    }

    protected override void DisconnectHandler(AndroidSurfaceView platformView)
    {
        platformView.SetOnTouchListener(null);
        platformView.Holder?.RemoveCallback(screen);
        screen?.Close();
        screen = null;
        windowsSystem?.Dispose();
        base.DisconnectHandler(platformView);
    }

    // 描く先がある間だけ、画面の更新に合わせて描く。裏に回ると描く先がなくなるので止まる
    private sealed class Screen(AndroidSurfaceView view, AndroidSurface surface, EvergineRenderer renderer, TouchGestures gestures)
        : Java.Lang.Object, ISurfaceHolderCallback, Choreographer.IFrameCallback, Android.Views.View.IOnTouchListener
    {
        private const long FrameGoal = 14_000_000; // 1コマにかけてよい時間（ナノ秒）。60 分の1秒より少し短く

        private bool running;
        // かかった時間を OS に伝えて、間に合う速さで CPU を動かしてもらう。ないと Pixel 8 で計算が3倍ほど遅い。使えない端末では null
        private PerformanceHintManager.Session? hint;

        public void SurfaceCreated(ISurfaceHolder holder) { }

        public void SurfaceChanged(ISurfaceHolder holder, Android.Graphics.Format format, int width, int height)
        {
            renderer.SetSurface(surface, view.SurfaceInfo, (uint)width, (uint)height);
            if (running) return;
            running = true;
            hint = (view.Context!.GetSystemService(Context.PerformanceHintService) as PerformanceHintManager)
                ?.CreateHintSession([Android.OS.Process.MyTid()], FrameGoal);
            Choreographer.Instance!.PostFrameCallback(this);
        }

        public void SurfaceDestroyed(ISurfaceHolder holder) => Stop();

        public void DoFrame(long frameTimeNanos)
        {
            if (!running) return;
            var start = Stopwatch.GetTimestamp();
            renderer.Frame();
            hint?.ReportActualWorkDuration((long)Stopwatch.GetElapsedTime(start).TotalNanoseconds);
            Choreographer.Instance!.PostFrameCallback(this);
        }

        public bool OnTouch(Android.Views.View? v, MotionEvent? e)
        {
            if (e is null) return false;
            var density = view.Resources!.DisplayMetrics!.Density;
            Point At(int i) => new(e.GetX(i) / density, e.GetY(i) / density);
            var index = e.ActionIndex;
            switch (e.ActionMasked)
            {
                case MotionEventActions.Down or MotionEventActions.PointerDown:
                    gestures.Down(e.GetPointerId(index), At(index));
                    break;
                case MotionEventActions.Move:
                    for (var i = 0; i < e.PointerCount; i++) gestures.Move(e.GetPointerId(i), At(i));
                    break;
                case MotionEventActions.Up or MotionEventActions.PointerUp:
                    gestures.Up(e.GetPointerId(index), At(index), TimeSpan.FromMilliseconds(e.EventTime));
                    break;
                case MotionEventActions.Cancel:
                    gestures.Cancel();
                    break;
            }
            return true;
        }

        public void Close()
        {
            Stop();
            renderer.Dispose();
        }

        private void Stop()
        {
            running = false;
            Choreographer.Instance!.RemoveFrameCallback(this);
            hint?.Close();
            hint = null;
        }
    }
}
