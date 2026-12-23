package tui

/*
#cgo LDFLAGS: ${SRCDIR}/libpulse.a -lm
#include "pulse.h"
*/
import "C"

import (
	"strings"
	"unsafe"
)

// Each renderer owns its cell cache. Blood borrows these pointer-free slices
// only during paint, so a Go scheduler thread switch cannot invalidate state.
type pulseBatch struct {
	ops                   []uint32
	styles                []byte
	ids                   map[string]uint32
	cells                 []uint64
	out                   []byte
	width, startY, prefix int
	raw                   bool
}

func (r *LightRenderer) pulseMove(x, y int) {
	p := &r.pulse
	if len(p.ops) == 0 {
		p.startY, p.prefix = r.y, r.queued.Len()
	}
	p.ops = append(p.ops, uint32(x), uint32(y), 0)
}

func (r *LightRenderer) pulseText(start int, code string) {
	p := &r.pulse
	end := r.queued.Len()
	if end == start {
		return
	}
	// Embedded controls (including visible CR/LF escapes) must stay ordered.
	if len(p.ops) == 0 || strings.ContainsRune(r.queued.String()[start:], '\x1b') {
		p.raw = true
		return
	}
	if code == "" {
		code = "\x1b[0m"
	}
	id := p.ids[code]
	if id == 0 {
		if p.ids == nil {
			p.ids = make(map[string]uint32)
			p.styles = []byte{0}
		}
		id = uint32(len(p.styles))
		p.ids[code] = id
		p.styles = append(p.styles, code...)
		p.styles = append(p.styles, 0)
	}
	p.ops = append(p.ops, uint32(start), uint32(end), id)
}

func (r *LightRenderer) paint() string {
	p := &r.pulse
	source := r.queued.String()
	defer func() { p.ops = p.ops[:0]; p.raw = false }()
	if len(p.styles) > 1<<20 {
		p.styles = nil
		p.ids = nil
		p.raw = true
	}
	if p.raw || r.width <= 0 || r.height <= 0 || r.width*r.height > 4<<20 {
		p.cells = nil
		return source
	}
	if len(p.ops) == 0 {
		return source
	}
	if p.width != r.width || len(p.cells) != r.width*r.height {
		p.width = r.width
		p.cells = make([]uint64, r.width*r.height)
	}
	size := len(source)*2 + 256
	if cap(p.out) < size {
		p.out = make([]byte, size)
	}
	p.out = p.out[:size]
	n := C.pulse_fzf(C.uint32_t(r.width), C.uint32_t(r.height), C.uint32_t(p.startY),
		(*C.uint32_t)(unsafe.Pointer(unsafe.SliceData(p.ops))), C.size_t(len(p.ops)),
		(*C.uint8_t)(unsafe.Pointer(unsafe.StringData(source))), C.size_t(len(source)),
		(*C.uint8_t)(unsafe.Pointer(unsafe.SliceData(p.styles))), C.size_t(len(p.styles)),
		(*C.uint64_t)(unsafe.Pointer(unsafe.SliceData(p.cells))), C.size_t(len(p.cells)),
		(*C.uint8_t)(unsafe.Pointer(unsafe.SliceData(p.out))), C.size_t(len(p.out)))
	if n == 0 {
		p.cells = nil
		return source
	}
	return source[:p.prefix] + string(p.out[:n])
}
