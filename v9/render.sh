#!/bin/sh
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
forms=v9
if [ "${1:-}" = --flex100 ]; then
    forms=flex100
    here="$here/../flex100"
    shift
fi
if [ "$#" -gt 1 ]; then
    echo "Usage: $0 [--flex100] [output-directory]" >&2
    exit 2
fi
case "$forms" in
    flex100) output=${1:-"$here/review"} ;;
    v9) output=${1:-"$here/renders"} ;;
esac
kicad=${KICAD_CLI:-kicad-cli}
if [ "$kicad" = kicad-cli ] && ! command -v "$kicad" >/dev/null 2>&1; then
    kicad=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
fi

scratch=$(mktemp -d "${TMPDIR:-/tmp}/gantu-v9-renders.XXXXXXXX")
trap 'rm -r -- "$scratch"' EXIT
mkdir -p "$output"

render_pair() {
    board=$1
    name=$2
    for side in top bottom; do
        "$kicad" pcb render --width 900 --height 850 --side "$side" \
            --background opaque --quality high --use-board-stackup-colors \
            --zoom 0.88 --output "$scratch/$side.png" "$here/$board"
    done
    magick "$scratch/top.png" "$scratch/bottom.png" +append "$output/$name.png"
}

if [ "$forms" = flex100 ]; then
    render_pair hagalu-fold/hagalu_fold.kicad_pcb hagalu-fold
    render_pair hagalu-straight/hagalu_straight.kicad_pcb hagalu-straight
    render_pair irulu/irulu_337_flex.kicad_pcb irulu-337
    exit 0
fi

render_pair hagalu/hagalu_v9_s6.kicad_pcb hagalu-s6
render_pair hagalu-fold-square/hagalu_v9_fold_square.kicad_pcb hagalu-fold-square
render_pair hagalu-fold-rect/hagalu_v9_fold_rect.kicad_pcb hagalu-fold-rect
render_pair irulu-337/irulu_v9_337.kicad_pcb irulu-337
render_pair irulu-large-cell/irulu_v9_large_cell.kicad_pcb irulu-larger-cell
