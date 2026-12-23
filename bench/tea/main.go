package main

import (
	tea "charm.land/bubbletea/v2"
	"os"
	"strings"
)

type viewer struct {
	lines       []string
	top, height int
}

func (m viewer) Init() tea.Cmd { return nil }
func (m viewer) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch x := msg.(type) {
	case tea.WindowSizeMsg:
		m.height = x.Height
	case tea.KeyPressMsg:
		switch x.String() {
		case "q":
			return m, tea.Quit
		case "G":
			m.top = max(0, len(m.lines)-m.height)
		case "g":
			m.top = 0
		case "j":
			m.top = min(m.top+1, max(0, len(m.lines)-m.height))
		case "k":
			m.top = max(0, m.top-1)
		}
	}
	return m, nil
}
func (m viewer) View() tea.View {
	v := tea.NewView(strings.Join(m.lines[m.top:min(len(m.lines), m.top+m.height)], "\n"))
	v.AltScreen = true
	return v
}
func main() {
	var m tea.Model
	if os.Args[1] == "--ops" {
		m = console{w: 80, h: 24}
	} else if os.Args[1] == "--services" {
		m = workload{services: true, height: 23}
	} else {
		data, err := os.ReadFile(os.Args[len(os.Args)-1])
		if err != nil {
			panic(err)
		}
		lines := strings.Split(strings.TrimSuffix(string(data), "\n"), "\n")
		if os.Args[1] == "--tasks" {
			m = workload{names: lines, done: make([]bool, len(lines)), height: 23}
		} else {
			m = viewer{lines: lines, height: 24}
		}
	}
	if _, err := tea.NewProgram(m, tea.WithFPS(120)).Run(); err != nil {
		panic(err)
	}
}
