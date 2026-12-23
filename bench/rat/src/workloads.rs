use crossterm::event::{self, Event, KeyCode};
use std::io;

pub fn run(services: bool, lines: &[&str]) -> io::Result<()> {
    let mut done = vec![false; lines.len()];
    let (mut top, mut selected, mut tick) = (0usize, 0usize, 0usize);
    ratatui::run(|terminal| {
        loop {
            terminal.draw(|frame| {
                let area = frame.area();
                let buf = frame.buffer_mut();
                let mut put = |y: usize, s: &str| {
                    buf.set_stringn(
                        0,
                        y as u16,
                        s,
                        area.width as usize,
                        if y == 0 {
                            ratatui::style::Style::default().fg(ratatui::style::Color::Cyan)
                        } else {
                            ratatui::style::Style::default()
                        },
                    );
                };
                let height = area.height.saturating_sub(1) as usize;
                if services {
                    put(
                        0,
                        &format!("Service snapshot {tick} | n refresh | q quit (simulated)"),
                    );
                    for i in 0..height.min(23) {
                        let cpu = (tick * 7 + i * 13) % 101;
                        let ms = (tick * 17 + i * 31) % 500;
                        let status = if ms >= 400 { "SLOW" } else { "OK" };
                        put(i + 1, &format!("api-{i}  CPU {cpu}%  p95 {ms}ms  {status}"));
                    }
                } else {
                    put(0, "Tasks | j/k move | x toggle | q quit (session only)");
                    if height > 0 {
                        top = top.min(selected).max((selected + 1).saturating_sub(height));
                    }
                    for i in top..lines.len().min(top + height) {
                        let cursor = if i == selected { '>' } else { ' ' };
                        let mark = if done[i] { 'x' } else { ' ' };
                        put(i - top + 1, &format!("{cursor} [{mark}] {}", lines[i]));
                    }
                }
            })?;
            if let Event::Key(key) = event::read()? {
                match key.code {
                    KeyCode::Char('q') => return Ok(()),
                    KeyCode::Char('n') if services => tick += 1,
                    KeyCode::Char('j') if selected + 1 < lines.len() => selected += 1,
                    KeyCode::Char('k') => selected = selected.saturating_sub(1),
                    KeyCode::Char('x') if !lines.is_empty() => done[selected] = !done[selected],
                    _ => {}
                }
            }
        }
    })
}
