// SPDX-License-Identifier: GPL-2.0-or-later
//! Optional observer beside the ordinary decdrm-data frame dispatch.
use crate::{DataDecoder, DataEvent, DataServiceConfig};
use std::io::{self, Write};

pub enum Sequence {
    /// Absolute frame number including lost frames, modulo 2^32.
    Frame(u32),
    /// Observation index when the source cannot count missing frames.
    Observation(u32),
}

/// One data stream before packet filtering. Signalling belongs to this stream.
pub struct RawFrame<'a> {
    pub stream: &'a [u8],
    pub crc_ok_hint: bool,
    pub service_id: u32,
    pub short_id: u8,
    pub label: &'a str,
    pub part_a: u32,
    pub part_b: u32,
    /// Complete SDC type 5 application bytes, including the application id bits.
    pub type5_data: &'a [u8],
    pub seq: Sequence,
    pub rx_time_us: Option<i64>,
    pub snr_cdb: Option<i16>,
    pub robustness: Option<u8>,
    pub from_file: bool,
}

fn matches(cfg: &DataServiceConfig, frame: &RawFrame<'_>) -> bool {
    cfg.packet_mode
        && cfg.data_unit_indicator
        && cfg.packet_id == 0
        && cfg.packet_len == DataServiceConfig::total_packet_len(179)
        && cfg.app_domain.sdc_value() == 1
        && frame.type5_data.starts_with(&[0, 0])
        && frame.part_a.checked_add(frame.part_b) == Some(728)
}

/// None disables export. The observer never determines the ordinary decoder's result.
pub fn dispatch<W: Write>(
    decoder: &mut DataDecoder,
    frame: RawFrame<'_>,
    export: Option<&mut Export<W>>,
) -> (Vec<DataEvent>, io::Result<bool>) {
    let status = match export {
        None => Ok(false),
        Some(out) => out.observe(decoder.config(), &frame),
    };
    (
        decoder.push_frame_with_hint(frame.stream, frame.crc_ok_hint),
        status,
    )
}

#[repr(u32)]
pub enum End {
    Normal = 0,
    Disconnect = 1,
    Error = 2,
}

/// One writer per source and connection. No bytes until the first match.
pub struct Export<W> {
    writer: Option<W>,
    id: u32,
    hello: String,
    frequency: u32,
    service: Vec<u8>,
}

impl<W: Write> Export<W> {
    pub fn new(writer: W, name: &str, frequency: u32) -> io::Result<Self> {
        // Restrict names to safe unescaped JSON string bytes.
        if name.is_empty()
            || name.len() > 255
            || !name
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b":/-_.".contains(&b))
        {
            return Err(io::Error::other("invalid source name"));
        }
        let hash = name.bytes().fold(0x811c9dc5u32, |h, b| {
            (h ^ u32::from(b)).wrapping_mul(0x01000193)
        });
        let hello = format!(
            r#"{{"name":"{name}","host":"DecDRM adapter 0.1","freq_hz":{frequency},"clock":"none"}}"#
        );
        Ok(Self {
            writer: Some(writer),
            id: hash.max(1),
            hello,
            frequency,
            service: Vec::new(),
        })
    }

    fn observe(&mut self, cfg: &DataServiceConfig, frame: &RawFrame<'_>) -> io::Result<bool> {
        if !matches(cfg, frame) {
            self.end(End::Normal)?;
            return Ok(false);
        }
        if frame.stream.len() != 728
            || frame.short_id > 3
            || frame.service_id > 0xffffff
            || frame.type5_data.len() > u16::MAX as usize
            || frame.label.len() > 1_048_592 - 22 - frame.type5_data.len()
            || frame.robustness.is_some_and(|v| v > 3)
        {
            self.end(End::Error)?;
            return Err(io::Error::other("invalid frame or service metadata"));
        }
        let mut s = frame.service_id.to_le_bytes().to_vec();
        // Packet mode, unit indicator, packet id, domain and length passed matches().
        s.extend([frame.short_id, 1, 1, 0, 1, 0]);
        s.extend(179u16.to_le_bytes());
        s.extend(frame.part_a.to_le_bytes());
        s.extend(frame.part_b.to_le_bytes());
        s.extend((frame.type5_data.len() as u16).to_le_bytes());
        s.extend(frame.type5_data);
        s.extend(frame.label.as_bytes());

        // A changed service or short id must not join an earlier salvage window.
        if !self.service.is_empty() && self.service[..5] != s[..5] {
            self.end(End::Normal)?;
        }
        if self.service != s {
            if self.service.is_empty() {
                self.record(4, 0, 0, self.hello.clone().as_bytes())?;
            }
            self.record(3, 0, 0, &s)?;
            self.service = s;
        }

        let (seq, mut flags) = match frame.seq {
            Sequence::Frame(n) => (n, 0u32),
            Sequence::Observation(n) => (n, 4),
        };
        if frame.from_file {
            flags |= 2;
        }
        let mut body = Vec::with_capacity(744);
        body.extend(self.frequency.to_le_bytes());
        body.extend(frame.snr_cdb.unwrap_or(i16::MIN).to_le_bytes());
        body.extend([frame.robustness.unwrap_or(255), 0]);
        body.extend(flags.to_le_bytes());
        body.extend([0; 4]);
        body.extend(frame.stream);
        self.record(1, seq, frame.rx_time_us.unwrap_or(0), &body)?;
        Ok(true)
    }

    pub fn end(&mut self, reason: End) -> io::Result<()> {
        if !self.service.is_empty() {
            self.record(5, 0, 0, &(reason as u32).to_le_bytes())?;
            self.service.clear();
        }
        Ok(())
    }

    fn record(&mut self, kind: u8, seq: u32, time: i64, payload: &[u8]) -> io::Result<()> {
        let mut bytes = Vec::with_capacity(32 + payload.len());
        bytes.extend(b"KCBX");
        bytes.extend([1, kind, 32, 0]);
        bytes.extend((payload.len() as u32).to_le_bytes());
        bytes.extend(self.id.to_le_bytes());
        bytes.extend(seq.to_le_bytes());
        bytes.extend(time.to_le_bytes());
        bytes.extend([0; 4]);
        bytes.extend(payload);

        let mut crc = u32::MAX;
        for byte in &bytes {
            crc ^= u32::from(*byte);
            for _ in 0..8 {
                crc = (crc >> 1) ^ (0xedb88320 & (crc & 1).wrapping_neg());
            }
        }
        bytes[28..32].copy_from_slice(&(!crc).to_le_bytes());

        // A short write followed by an error makes the stream unusable.
        let mut writer = self
            .writer
            .take()
            .ok_or_else(|| io::Error::other("closed writer"))?;
        writer.write_all(&bytes)?;
        if kind == 5 {
            writer.flush()?;
        }
        self.writer = Some(writer);
        Ok(())
    }
}
