use crossterm::event::{self, Event, KeyCode};
use ratatui::{
    Frame,
    layout::{
        Constraint::{Fill, Length},
        Layout, Rect,
    },
    style::Stylize,
    text::Line,
    widgets::{Block, Clear, Paragraph, Row, Table},
};
use std::io;

const TABS: [&str; 3] = ["Production", "Staging", "Development"];
const GROUPS: [&str; 6] = [
    "Gateway",
    "Payments",
    "Search",
    "Inventory",
    "Workers",
    "Analytics",
];

#[derive(Default)]
struct Console {
    tab: usize,
    group: usize,
    tick: usize,
    help: bool,
}

fn panel() -> Block<'static> {
    Block::bordered()
        .border_type(ratatui::widgets::BorderType::Rounded)
        .border_style(ratatui::style::Color::DarkGray)
}

impl Console {
    fn draw(&self, f: &mut Frame) {
        let area = f.area();
        let (w, h) = (area.width, area.height);
        if w < 64 || h < 16 {
            f.render_widget("Resize to 64x16 or larger", area);
            return;
        }
        let [tabs, cards, body, footer] =
            Layout::vertical([Length(1), Length(4), Fill(1), Length(1)]).areas(area);
        for (i, r) in Layout::horizontal([Length(16); 3])
            .split(tabs)
            .iter()
            .enumerate()
        {
            let name = TABS[i];
            if i == self.tab {
                f.render_widget(format!("[{name}]").black().on_cyan(), *r)
            } else {
                f.render_widget(name, *r)
            }
        }
        let n = self.tick * 7 + self.tab * 17 + self.group * 13;
        let metrics = [
            ("Throughput", format!("{} req/s", 800 + n % 500)),
            ("P95 latency", format!("{} ms", 20 + n % 180)),
            ("Health", format!("{} alerts", n % 7)),
        ];
        let slots = Layout::horizontal([Length(w / 3), Length(w / 3), Fill(1)]).split(cards);
        for ((label, value), rect) in metrics.into_iter().zip(slots.iter()) {
            f.render_widget(
                Paragraph::new(vec![
                    Line::from(label.dark_gray()),
                    Line::from(value.cyan()),
                ])
                .block(panel()),
                *rect,
            );
        }
        let [side, table] = Layout::horizontal([Length(20), Fill(1)]).areas(body);
        let mut menu = vec![Line::from("Services".cyan())];
        for (i, name) in GROUPS.iter().enumerate() {
            menu.push(if i == self.group {
                Line::from(format!("> {name}").black().on_cyan())
            } else {
                Line::from(format!("  {name}"))
            });
        }
        f.render_widget(Paragraph::new(menu).block(panel()), side);
        let rows = (1..usize::from(h - 8)).map(|i| {
            let n = self.tick * 7 + self.tab * 11 + self.group * 23 + i * 13;
            let ms = n * 3 % 500;
            Row::new([
                format!("{}-{i}", GROUPS[self.group]),
                format!("{}%", n % 101),
                format!("{ms} ms"),
                if ms >= 400 { "SLOW" } else { "OK" }.to_owned(),
            ])
        });
        f.render_widget(
            Table::new(rows, [Length(w - 46), Length(8), Length(8), Length(8)])
                .column_spacing(0)
                .header(Row::new(["Instance", "CPU", "P95", "State"]).cyan())
                .block(panel()),
            table,
        );
        f.render_widget(
            format!(
                "Sample {}  |  t env   j/k group   n refresh   ? help   q quit",
                self.tick
            )
            .cyan(),
            footer,
        );
        if self.help {
            let dialog = Rect::new((w - 36) / 2, (h - 7) / 2, 36, 7);
            f.render_widget(Clear, dialog);
            f.render_widget(Paragraph::new("Keyboard shortcuts\nt       Next environment\nj / k   Select service group\nn       Refresh sample\n?       Close help").block(panel()),dialog);
        }
    }
}

pub fn run() -> io::Result<()> {
    let mut s = Console::default();
    ratatui::run(|term| {
        loop {
            term.draw(|f| s.draw(f))?;
            if let Event::Key(k) = event::read()? {
                match k.code {
                    KeyCode::Char('q') => return Ok(()),
                    KeyCode::Char('?') => s.help = !s.help,
                    KeyCode::Esc | KeyCode::Enter => s.help = false,
                    _ if s.help => {}
                    KeyCode::Char('t') => s.tab = (s.tab + 1) % TABS.len(),
                    KeyCode::Char('j') => s.group = (s.group + 1) % GROUPS.len(),
                    KeyCode::Char('k') => s.group = (s.group + GROUPS.len() - 1) % GROUPS.len(),
                    KeyCode::Char('n') => s.tick += 1,
                    _ => {}
                }
            }
        }
    })
}
