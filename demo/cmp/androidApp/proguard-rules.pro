# Filament の Builder は、mFinalizer が回収されると中身も消える。
# R8 が「使われていない」と見て mFinalizer を省くと、作っている途中で消えて落ちることがある。
-keep class com.google.android.filament.**$Builder { *** mFinalizer; }
