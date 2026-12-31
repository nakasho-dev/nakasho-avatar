using Microsoft.Maui.Controls;
using Microsoft.Maui.Graphics;

namespace AvatarDemo;

// 画面。縦長では下に、横長では右にボタンを並べる
public class MainPage : ContentPage
{
    private static readonly Color Paper = Color.FromArgb("#DFB97F");
    private static readonly Color Ink = Color.FromArgb("#17110C");
    private static readonly Color ButtonWhite = Color.FromArgb("#FFFDF8");
    private static readonly Color Selected = Color.FromArgb("#F28A30");

    private readonly MotionPlayer player;
    private readonly Dictionary<Motion, Button> buttons = [];
    private readonly Grid root = [];
    private readonly ScrollView panel = new();

    public MainPage(MotionPlayer player)
    {
        this.player = player;
        BackgroundColor = Paper;
        SafeAreaEdges = new SafeAreaEdges(SafeAreaRegions.Container);

        var title = new VerticalStackLayout
        {
            Padding = new Thickness(16, 8),
            Children =
            {
                new Label { Text = "卒業帽のねずみ", FontSize = 20, FontAttributes = FontAttributes.Bold, TextColor = Ink },
                new Label { Text = "MAUI + Evergine", FontSize = 13, TextColor = Ink },
            },
        };
        var stage = new Grid { RowDefinitions = [new(GridLength.Auto), new(GridLength.Star)] };
        stage.Add(title);
        stage.Add(new MouseView(player), 0, 1);

        panel.Content = ButtonGrid();
        root.Add(stage);
        root.Add(panel);
        Content = root;

        SizeChanged += (_, _) => Arrange();
        Loaded += (_, _) =>
        {
            player.Changed += Refresh;
            Refresh();
        };
        Unloaded += (_, _) => player.Changed -= Refresh;
    }

    private Grid ButtonGrid()
    {
        var grid = new Grid
        {
            Margin = 16,
            ColumnSpacing = 8,
            RowSpacing = 8,
            ColumnDefinitions = [new(GridLength.Star), new(GridLength.Star), new(GridLength.Star)],
        };
        foreach (var (index, motion) in Enum.GetValues<Motion>().Index())
        {
            var button = new Button
            {
                Text = motion.Label(),
                FontAttributes = FontAttributes.Bold,
                // 3列に1行で収めるため、端末の文字サイズでは大きくしない
                FontAutoScalingEnabled = false,
                LineBreakMode = LineBreakMode.NoWrap,
                TextColor = Ink,
                BorderColor = Ink,
                BorderWidth = 2,
                CornerRadius = 14,
                MinimumHeightRequest = 48,
                Padding = 2,
            };
            button.Clicked += (_, _) => player.Request(motion);
            buttons[motion] = button;
            if (index % 3 == 0) grid.RowDefinitions.Add(new(GridLength.Auto));
            grid.Add(button, index % 3, index / 3);
        }
        return grid;
    }

    private void Arrange()
    {
        var wide = Width > Height;
        root.RowDefinitions = wide ? [new(GridLength.Star)] : [new(GridLength.Star), new(GridLength.Auto)];
        root.ColumnDefinitions = wide ? [new(GridLength.Star), new(320)] : [new(GridLength.Star)];
        Grid.SetRow(panel, wide ? 0 : 1);
        Grid.SetColumn(panel, wide ? 1 : 0);

        // 幅の狭い端末では、いちばん長い7文字が入る大きさまで小さくする
        var buttonWidth = ((wide ? 320 : Width) - 48) / 3;
        foreach (var button in buttons.Values)
            button.FontSize = Math.Min(15, Math.Floor((buttonWidth - 4) / 7));
    }

    private void Refresh()
    {
        var playing = player.Play.Motion;
        var sitting = playing is Motion.SitDown or Motion.SitIdle or Motion.StandUp;
        foreach (var (motion, button) in buttons)
        {
            button.BackgroundColor = motion == playing ? Selected : ButtonWhite;
            button.IsEnabled = motion != Motion.StandUp || sitting;
            button.Opacity = button.IsEnabled ? 1 : 0.4;
        }
    }
}
