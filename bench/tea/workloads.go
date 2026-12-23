package main

import (
	tea "charm.land/bubbletea/v2"
	"fmt"
	"strings"
)

type workload struct {
	services                    bool
	names                       []string
	done                        []bool
	selected, top, tick, height int
}

func (m workload) Init() tea.Cmd { return nil }
func (m workload) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch x := msg.(type) {
	case tea.WindowSizeMsg:
		m.height = max(0, x.Height-1)
	case tea.KeyPressMsg:
		switch x.String() {
		case "q":
			return m, tea.Quit
		case "n":
			m.tick++
		case "j":
			if m.selected+1 < len(m.names) {
				m.selected++
			}
		case "k":
			m.selected = max(0, m.selected-1)
		case "x":
			if len(m.names) > 0 {
				m.done[m.selected] = !m.done[m.selected]
			}
		}
	}
	if m.height > 0 {
		m.top = max(min(m.top, m.selected), m.selected+1-m.height)
	}
	return m, nil
}
func (m workload) View() tea.View {
	var b strings.Builder
	if m.services {
		fmt.Fprintf(&b, "\x1b[36mService snapshot %d | n refresh | q quit (simulated)\x1b[0m", m.tick)
		for i := 0; i < min(23, m.height); i++ {
			cpu, ms := (m.tick*7+i*13)%101, (m.tick*17+i*31)%500
			status := "OK"
			if ms >= 400 {
				status = "SLOW"
			}
			fmt.Fprintf(&b, "\napi-%d  CPU %d%%  p95 %dms  %s", i, cpu, ms, status)
		}
	} else {
		b.WriteString("\x1b[36mTasks | j/k move | x toggle | q quit (session only)\x1b[0m")
		for i := m.top; i < min(len(m.names), m.top+m.height); i++ {
			cursor, mark := " ", " "
			if m.selected == i {
				cursor = ">"
			}
			if m.done[i] {
				mark = "x"
			}
			fmt.Fprintf(&b, "\n%s [%s] %s", cursor, mark, m.names[i])
		}
	}
	v := tea.NewView(b.String())
	v.AltScreen = true
	return v
}
