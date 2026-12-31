namespace AvatarDemo;

// 名前はモデルに入っている動きの名前と同じ。並び順がボタンの順
public enum Motion
{
    Idle, Walk, Run,
    Jump, Wave, Bow,
    Talk, Dance, HatToss,
    SitDown, SitIdle, StandUp,
}

public static class MotionInfo
{
    public static string Label(this Motion motion) => motion switch
    {
        Motion.Idle => "待機",
        Motion.Walk => "ペタペタ歩く",
        Motion.Run => "走る",
        Motion.Jump => "ジャンプ",
        Motion.Wave => "手をふる",
        Motion.Bow => "おじぎ",
        Motion.Talk => "話す",
        Motion.Dance => "おどる",
        Motion.HatToss => "帽子投げ",
        Motion.SitDown => "すわる",
        Motion.SitIdle => "すわって待機",
        Motion.StandUp => "立ちあがる",
        _ => throw new ArgumentOutOfRangeException(nameof(motion)),
    };

    public static bool Loops(this Motion motion) =>
        motion is Motion.Idle or Motion.Walk or Motion.Run or Motion.Talk or Motion.Dance or Motion.SitIdle;
}

// Number は始めるたびに増えるので、同じ動きのやり直しも別の Play になる
public record Play(Motion Motion, int Number);

public class MotionPlayer
{
    private Motion? next;

    public Play Play { get; private set; } = new(Motion.Idle, 0);

    public event Action? Changed;

    // ボタンが押されたとき
    public void Request(Motion motion)
    {
        next = null;
        switch (Play.Motion)
        {
            case Motion.SitDown:
                // すわり終えてから次へ
                if (motion is not (Motion.SitDown or Motion.SitIdle)) next = motion;
                break;
            case Motion.SitIdle:
                if (motion is not (Motion.SitDown or Motion.SitIdle))
                {
                    Start(Motion.StandUp);
                    next = motion;
                }
                break;
            case Motion.StandUp:
                if (motion != Motion.StandUp) next = motion;
                break;
            default:
                if (motion != Motion.StandUp && !(motion == Play.Motion && motion.Loops())) Start(motion);
                break;
        }
    }

    // 1回だけの動きが終わったとき
    public void Finished(Play ended)
    {
        if (ended != Play) return;
        var wanted = next;
        next = null;
        if (ended.Motion != Motion.SitDown)
        {
            Start(wanted is { } motion && motion != Motion.StandUp ? motion : Motion.Idle);
        }
        else if (wanted is null)
        {
            Start(Motion.SitIdle);
        }
        else
        {
            Start(Motion.StandUp);
            next = wanted;
        }
    }

    private void Start(Motion motion)
    {
        // 立った姿勢から「すわって待機」を選んだら、先にすわる
        if (motion == Motion.SitIdle && Play.Motion != Motion.SitDown) motion = Motion.SitDown;
        Play = new(motion, Play.Number + 1);
        Changed?.Invoke();
    }
}
