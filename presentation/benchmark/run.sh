#!/usr/bin/env bash
# Почергові заміри обох версій, результат — results.csv (version,round,ms,alloc_mb,profit).
set -e
cd "$(dirname "$0")"
dotnet build BenchSimple -c Release -v q -nologo >/dev/null
dotnet build BenchFull -c Release -v q -nologo >/dev/null
echo "version,round,ms,alloc_mb,profit" > results.csv
for round in 1 2 3 4 5 6; do
  for v in Simple Full; do
    "Bench$v/bin/Release/net10.0/Bench$v" 5 | awk -v v=$v -v r=$round '{print v "," r "," $1 "," $2 "," $3}' >> results.csv
  done
done
