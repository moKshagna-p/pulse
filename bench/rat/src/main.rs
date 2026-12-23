mod ops;
mod workloads;
use crossterm::event::{self, Event, KeyCode};
use std::{env, fs, io};

fn main() -> io::Result<()> {
    let arg = env::args().nth(1).unwrap();
    if arg == "--ops" {
        return ops::run();
    }
    if arg == "--services" {
        return workloads::run(true, &[]);
    }
    let tasks = arg == "--tasks";
    let text = fs::read_to_string(if tasks {
        env::args().nth(2).unwrap()
    } else {
        arg
    })?;
    let lines: Vec<_> = text.lines().collect();
    if tasks {
        return workloads::run(false, &lines);
    }
    ratatui::run(|terminal| {
        let mut top: usize = 0;
        loop {
            terminal.draw(|frame| {
                let area = frame.area();
                let buf = frame.buffer_mut();
                for (y, line) in lines[top..].iter().take(area.height as usize).enumerate() {
                    buf.set_stringn(
                        0,
                        y as u16,
                        line,
                        area.width as usize,
                        ratatui::style::Style::default(),
                    );
                }
            })?;
            if let Event::Key(key) = event::read()? {
                match key.code {
                    KeyCode::Char('G') => {
                        top = lines.len().saturating_sub(terminal.size()?.height as usize)
                    }
                    KeyCode::Char('g') => top = 0,
                    KeyCode::Char('j') => {
                        top = (top + 1)
                            .min(lines.len().saturating_sub(terminal.size()?.height as usize))
                    }
                    KeyCode::Char('k') => top = top.saturating_sub(1),
                    KeyCode::Char('q') => return Ok(()),
                    _ => {}
                }
            }
        }
    })
}
