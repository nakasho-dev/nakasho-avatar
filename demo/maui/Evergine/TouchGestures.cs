using Microsoft.Maui.Graphics;

namespace AvatarDemo;

// 1本指でなぞると回し、2本指で広げると大きくし、2回たたくと元に戻す。座標は端末に依存しない大きさ
internal sealed class TouchGestures(AvatarApplication application)
{
    private readonly Dictionary<long, Point> fingers = [];
    private double travel;
    private (Point At, TimeSpan Time)? lastTap;

    public void Down(long finger, Point at)
    {
        travel = fingers.Count > 0 ? double.PositiveInfinity : 0; // 2本目が触れたら、たたいたことにしない
        fingers[finger] = at;
    }

    public void Move(long finger, Point at)
    {
        if (!fingers.TryGetValue(finger, out var before)) return;
        var gap = fingers.Count > 1 ? Spread() : 0;
        fingers[finger] = at;
        if (fingers.Count > 1)
        {
            if (gap > 0) application.Zoom((float)(Spread() / gap));
            return;
        }
        travel += before.Distance(at);
        application.Rotate((float)(at.X - before.X), (float)(at.Y - before.Y));
    }

    public void Up(long finger, Point at, TimeSpan time)
    {
        if (!fingers.Remove(finger) || fingers.Count > 0 || travel > 8) return;
        var again = lastTap is { } tap && (time - tap.Time).TotalMilliseconds < 350 && tap.At.Distance(at) < 40;
        if (again) application.ResetView();
        lastTap = again ? null : (at, time);
    }

    public void Cancel() => fingers.Clear();

    private double Spread()
    {
        using var points = fingers.Values.GetEnumerator();
        points.MoveNext();
        var first = points.Current;
        points.MoveNext();
        return first.Distance(points.Current);
    }
}
