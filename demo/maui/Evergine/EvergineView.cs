using Microsoft.Maui.Controls;
using Microsoft.Maui.Graphics;

namespace AvatarDemo;

// Evergine が描くネイティブの画面を置く場所
public class EvergineView(AvatarApplication application) : View
{
    public AvatarApplication Application => application;

    // 描く準備に失敗したとき
    public event Action<string>? Failed;

    public void Fail(string detail) => Failed?.Invoke(detail);
}
