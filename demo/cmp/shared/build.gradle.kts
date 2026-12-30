import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.kotlin.multiplatform.library)
    alias(libs.plugins.compose.multiplatform)
    alias(libs.plugins.compose.compiler)
}

kotlin {
    android {
        namespace = "dev.nakasho.avatar.demo.shared"
        // Compose Multiplatform 1.13 は 37.1 以上でないとビルドできない
        compileSdk { version = release(37) { minorApiLevel = 1 } }
        minSdk = 31
        compilerOptions { jvmTarget = JvmTarget.JVM_11 }
        withHostTest {}
    }

    listOf(iosArm64(), iosSimulatorArm64()).forEach { target ->
        target.binaries.framework {
            baseName = "Shared"
            isStatic = true
        }
    }

    sourceSets {
        commonMain.dependencies {
            implementation(libs.compose.runtime)
            implementation(libs.compose.foundation)
            implementation(libs.compose.material3)
            implementation(libs.compose.ui)
        }
        androidMain.dependencies {
            implementation(libs.lifecycle.runtime.compose)
            implementation(libs.filament)
            implementation(libs.filament.gltfio)
            implementation(libs.filament.utils)
        }
        commonTest.dependencies {
            implementation(libs.kotlin.test)
        }
    }
}
