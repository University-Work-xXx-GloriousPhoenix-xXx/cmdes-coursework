#!/usr/bin/env bash
# Experiments of section 4. The CSV files go to the directory given as the argument,
# by default to docs/coursework/data, where the report reads them.
set -euo pipefail
out=$(realpath -m "${1:-$(dirname "$0")/../../docs/coursework/data}")
mkdir -p "$out"
cd "$(dirname "$0")"
dotnet build -c Release -v q
e="dotnet bin/Release/net10.0/Experiments.dll"
for k in 0 150 300; do
  $e transient --out "$out/k$k" --k "$k" --time 300000 --step 2000 --seeds 5 --warmup 0
done
for w in 0 2000 20000; do
  $e pilot --out "$out/warmup$w" --runs 100 --warmup "$w" --time $((198000 + w))
done
$e pilot --out "$out" --k 0
$e grid --out "$out" --from 0 --to 300 --step 25
$e grid --out "$out" --name refine --from 0 --to 30 --step 5 --runs 320
$e optimum --out "$out" --k 0
for law in gamma normal wait; do
  $e distribution --out "$out/$law" --law "$law" --every 20 --time 400000
done
