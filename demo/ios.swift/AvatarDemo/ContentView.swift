import SwiftUI

struct ContentView: View {
    @State private var player = MotionPlayer()

    var body: some View {
        GeometryReader { window in
            let isWide = window.size.width > window.size.height
            // if で分けると回転のたびに 3D を読み直すので、並べ方だけを替える。
            let layout = isWide ? AnyLayout(HStackLayout(spacing: 0)) : AnyLayout(VStackLayout(spacing: 0))
            layout {
                VStack(alignment: .leading, spacing: 0) {
                    title
                    AvatarView(play: player.play, onFinished: player.finished)
                }
                if isWide {
                    ScrollView { buttons }.frame(width: 320)
                } else {
                    buttons
                }
            }
        }
        .background(Color.paper)
    }

    private var title: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("卒業帽のねずみ").font(.system(size: 20, weight: .bold))
            Text("Swift + RealityKit").font(.system(size: 13))
        }
        .foregroundStyle(Color.ink)
        .padding([.top, .horizontal], 16)
    }

    private var buttons: some View {
        LazyVGrid(columns: Array(repeating: GridItem(spacing: 8), count: 3), spacing: 8) {
            ForEach(Motion.allCases, id: \.self) { motion in
                MotionButton(motion: motion, isSelected: motion == player.play.motion) {
                    player.request(motion)
                }
                .disabled(motion == .standUp && !player.isSitting)
            }
        }
        .padding(16)
    }
}

private struct MotionButton: View {
    let motion: Motion
    let isSelected: Bool
    let action: () -> Void

    @Environment(\.isEnabled) private var isEnabled

    var body: some View {
        Button(action: action) {
            Text(motion.label)
                .font(.system(size: 15, weight: .bold))
                .lineLimit(1)
                .minimumScaleFactor(0.7)
                .padding(.horizontal, 6)
                .frame(maxWidth: .infinity, minHeight: 48)
                .foregroundStyle(Color.ink)
                .background(isSelected ? Color.accentColor : Color.card, in: shape)
                .overlay { shape.strokeBorder(Color.ink, lineWidth: 2) }
                .contentShape(shape)
        }
        .buttonStyle(.plain)
        .opacity(isEnabled ? 1 : 0.4)
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }

    private var shape: RoundedRectangle { RoundedRectangle(cornerRadius: 14) }
}

private extension Color {
    static let paper = Color(red: 0xDF / 255, green: 0xB9 / 255, blue: 0x7F / 255)
    static let ink = Color(red: 0x17 / 255, green: 0x11 / 255, blue: 0x0C / 255)
    static let card = Color(red: 0xFF / 255, green: 0xFD / 255, blue: 0xF8 / 255)
}
