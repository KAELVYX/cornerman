#!/bin/sh
# render_all.sh <out folder> <samples>   every layer, both views
OUT=$1; SPP=$2; HERE=$(dirname "$0")
one() { [ -s "$OUT/$1-$2.png" ] || python -W ignore "$HERE/ring.py" "$1" "$2" "$3" "$4" "$SPP" "$OUT/$1-$2.png" "$5" >/dev/null 2>&1; echo "$1 $2 $(date +%T)"; }
W="wide 2304 1296"; T="tall 1800 1688"
one handL $W 0.11,0.54,0.39,0.70
one handR $W 0.61,0.54,0.90,0.70
one mic   $W 0.45,0,0.55,0.52
one handL $T 0.18,0.46,0.46,0.70
one handR $T 0.54,0.46,0.83,0.70
one mic   $T 0.45,0,0.55,0.55
one set   $W 0,0,1,1
one body  $W 0,0.3,1,1
one set   $T 0,0,1,1
one body  $T 0,0.35,1,1
echo all done
