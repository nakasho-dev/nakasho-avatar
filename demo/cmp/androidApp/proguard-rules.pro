# filament-kmp のネイティブ側は、このクラスとメソッドを名前で探す。
# R8 が名前を変えたり省いたりすると、起動したときに落ちる。ライブラリはこの設定を持っていない。
-keep class io.github.erkko68.filament.jni.FilaCallback { *; }
