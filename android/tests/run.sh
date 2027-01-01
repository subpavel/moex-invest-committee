#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
if command -v javac >/dev/null 2>&1; then compiler=javac; else compiler="java -m jdk.compiler/com.sun.tools.javac.Main"; fi
$compiler -d "$tmp" app/src/main/java/io/github/subpavel/moexcommittee/OriginPolicy.java tests/OriginPolicyTest.java
java -cp "$tmp" io.github.subpavel.moexcommittee.OriginPolicyTest
