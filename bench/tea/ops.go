package main

import (
	tea "charm.land/bubbletea/v2"
	"fmt"
	"github.com/charmbracelet/x/ansi"
	"strings"
)

var tabs = []string{"Production", "Staging", "Development"}
var groups = []string{"Gateway", "Payments", "Search", "Inventory", "Workers", "Analytics"}

type console struct {
	w, h, tab, group, tick int
	help                   bool
}

func (s console) Init() tea.Cmd { return nil }
func (s console) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch m := msg.(type) {
	case tea.WindowSizeMsg:
		s.w, s.h = m.Width, m.Height
	case tea.KeyPressMsg:
		switch m.String() {
		case "q":
			return s, tea.Quit
		case "?":
			s.help = !s.help
		case "esc", "enter":
			s.help = false
		default:
			if !s.help {
				switch m.String() {
				case "j":
					s.group = (s.group + 1) % len(groups)
				case "k":
					s.group = (s.group + len(groups) - 1) % len(groups)
				case "t":
					s.tab = (s.tab + 1) % len(tabs)
				case "n":
					s.tick++
				}
			}
		}
	}
	return s, nil
}

const (
	accent   = "\x1b[36m"
	muted    = "\x1b[90m"
	selected = "\x1b[30;46m"
	reset    = "\x1b[0m"
	wall     = muted + "│" + reset
)

func edge(w int, top bool) string {
	line := strings.Repeat("─", w-2)
	if top {
		return muted + "╭" + line + "╮" + reset
	}
	return muted + "╰" + line + "╯" + reset
}
func cell(text, style string, w int) string {
	return style + text + reset + strings.Repeat(" ", w-len(text))
}

func (s console) View() tea.View {
	v := tea.NewView("Resize to 64x16 or larger")
	v.AltScreen = true
	if s.w < 64 || s.h < 16 {
		return v
	}
	page := make([]string, s.h)
	for i, name := range tabs {
		if i == s.tab {
			page[0] += cell("["+name+"]", selected, 16)
		} else {
			page[0] += cell(name, "", 16)
		}
	}
	n := s.tick*7 + s.tab*17 + s.group*13
	labels := []string{"Throughput", "P95 latency", "Health"}
	values := []string{fmt.Sprintf("%d req/s", 800+n%500), fmt.Sprintf("%d ms", 20+n%180), fmt.Sprintf("%d alerts", n%7)}
	for i, width := range []int{s.w / 3, s.w / 3, s.w - 2*(s.w/3)} {
		page[1] += edge(width, true)
		page[2] += wall + cell(labels[i], muted, width-2) + wall
		page[3] += wall + cell(values[i], accent, width-2) + wall
		page[4] += edge(width, false)
	}
	page[5] = edge(20, true) + edge(s.w-20, true)
	page[6] = wall + cell("Services", accent, 18) + wall + wall + accent + fmt.Sprintf("%-*s%-8s%-8s%-8s", s.w-46, "Instance", "CPU", "P95", "State") + reset + wall
	for i := 1; i < s.h-8; i++ {
		name, style := "", ""
		if i <= len(groups) {
			name = "  " + groups[i-1]
			if i-1 == s.group {
				name = "> " + groups[i-1]
				style = selected
			}
		}
		n := s.tick*7 + s.tab*11 + s.group*23 + i*13
		ms := n * 3 % 500
		state := "OK"
		if ms >= 400 {
			state = "SLOW"
		}
		cells := fmt.Sprintf("%-*s%-8s%-8s%-8s", s.w-46, fmt.Sprintf("%s-%d", groups[s.group], i), fmt.Sprintf("%d%%", n%101), fmt.Sprintf("%d ms", ms), state)
		page[i+6] = wall + cell(name, style, 18) + wall + wall + cells + wall
	}
	page[s.h-2] = edge(20, false) + edge(s.w-20, false)
	page[s.h-1] = accent + fmt.Sprintf("Sample %d  |  t env   j/k group   n refresh   ? help   q quit", s.tick) + reset
	if s.help {
		lines := []string{edge(36, true)}
		for _, line := range []string{"Keyboard shortcuts", "t       Next environment", "j / k   Select service group", "n       Refresh sample", "?       Close help"} {
			lines = append(lines, wall+cell(line, "", 34)+wall)
		}
		lines = append(lines, edge(36, false))
		x := (s.w - 36) / 2
		for i, line := range lines {
			y := (s.h-7)/2 + i
			page[y] = ansi.Cut(page[y], 0, x) + reset + line + ansi.Cut(page[y], x+36, s.w)
		}
	}
	v.SetContent(strings.Join(page, "\n"))
	return v
}
