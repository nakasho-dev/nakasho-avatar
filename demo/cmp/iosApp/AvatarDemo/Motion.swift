/// AvatarView が使う動きの一覧。ボタンの文字や次の動きの決め方は Kotlin 側(shared の Motion.kt)にある。
enum Motion: String, CaseIterable {
    case idle = "Idle", walk = "Walk", run = "Run"
    case jump = "Jump", wave = "Wave", bow = "Bow"
    case talk = "Talk", dance = "Dance", hatToss = "HatToss"
    case sitDown = "SitDown", sitIdle = "SitIdle", standUp = "StandUp"

    var loops: Bool {
        switch self {
        case .idle, .walk, .run, .talk, .dance, .sitIdle: true
        default: false
        }
    }
}

enum MotionPlayer {
    /// number は始めるたびに増える。同じ動きのやり直しも、別の再生として区別できる。
    struct Play: Equatable {
        let motion: Motion
        let number: Int
    }
}
