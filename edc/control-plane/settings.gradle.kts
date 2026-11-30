pluginManagement {
    repositories { mavenCentral(); gradlePluginPortal() }
}

dependencyResolutionManagement {
    repositories { mavenCentral(); mavenLocal() }
}

rootProject.name = "intralog-control-plane"
include(":provider", ":consumer", ":policy-functions")
