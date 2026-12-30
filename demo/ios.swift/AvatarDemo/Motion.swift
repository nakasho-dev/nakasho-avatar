import Observation

/// 動きの一覧。名前は GLB のクリップ名と同じ。
enum Motion: String, CaseIterable {
    case idle = "Idle", walk = "Walk", run = "Run"
    case jump = "Jump", wave = "Wave", bow = "Bow"
    case talk = "Talk", dance = "Dance", hatToss = "HatToss"
    case sitDown = "SitDown", sitIdle = "SitIdle", standUp = "StandUp"

    var label: String {
        switch self {
        case .idle: "待機"
        case .walk: "ペタペタ歩く"
        case .run: "走る"
        case .jump: "ジャンプ"
        case .wave: "手をふる"
        case .bow: "おじぎ"
        case .talk: "話す"
        case .dance: "おどる"
        case .hatToss: "帽子投げ"
        case .sitDown: "すわる"
        case .sitIdle: "すわって待機"
        case .standUp: "立ちあがる"
        }
    }

    var loops: Bool {
        switch self {
        case .idle, .walk, .run, .talk, .dance, .sitIdle: true
        default: false
        }
    }
}

/// 今の動きと、次に続ける動きを決める。すわった姿勢からは、必ず立ちあがってから次へ移る。
@MainActor @Observable
final class MotionPlayer {
    /// number は始めるたびに増える。同じ動きのやり直しも、別の再生として区別できる。
    struct Play: Equatable {
        let motion: Motion
        let number: Int
    }

    private(set) var play = Play(motion: .idle, number: 0)
    @ObservationIgnored private var next: Motion?

    var isSitting: Bool { [.sitDown, .sitIdle, .standUp].contains(play.motion) }

    /// ボタンが押されたとき。
    func request(_ motion: Motion) {
        next = nil
        switch play.motion {
        case .sitDown:
            if motion != .sitDown && motion != .sitIdle { next = motion }
        case .sitIdle:
            if motion != .sitDown && motion != .sitIdle {
                start(.standUp)
                next = motion
            }
        case .standUp:
            if motion != .standUp { next = motion }
        default:
            if motion != .standUp && !(motion == play.motion && motion.loops) { start(motion) }
        }
    }

    /// 1回だけの動きが終わったとき。古い再生からの知らせは無視する。
    func finished(_ ended: Play) {
        guard ended == play else { return }
        let wanted = next
        next = nil
        if ended.motion != .sitDown {
            start(wanted == .standUp ? .idle : wanted ?? .idle)
        } else if let wanted {
            start(.standUp)
            next = wanted
        } else {
            start(.sitIdle)
        }
    }

    private func start(_ motion: Motion) {
        // 立ったまま「すわって待機」は選べないので、すわる動きから始める。
        let first = motion == .sitIdle && play.motion != .sitDown ? .sitDown : motion
        play = Play(motion: first, number: play.number + 1)
    }
}
