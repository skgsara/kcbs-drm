// SPDX-License-Identifier: GPL-2.0-or-later
//! Synthetic host interface. No DecDRM crate or demodulator is linked.
pub mod export;
use export::{End, Export, RawFrame, Sequence, dispatch};
use std::io::{self, Read, Write};

pub struct Domain(u8);
impl Domain {
    fn sdc_value(&self) -> u8 {
        self.0
    }
}

pub struct DataServiceConfig {
    packet_mode: bool,
    data_unit_indicator: bool,
    packet_id: u8,
    app_domain: Domain,
    packet_len: usize,
}
impl DataServiceConfig {
    fn total_packet_len(n: u8) -> usize {
        usize::from(n) + 3
    }
}

pub struct DataDecoder(DataServiceConfig);
pub struct DataEvent(Vec<u8>, bool);
impl DataDecoder {
    fn config(&self) -> &DataServiceConfig {
        &self.0
    }
    fn push_frame_with_hint(&mut self, bytes: &[u8], hint: bool) -> Vec<DataEvent> {
        vec![DataEvent(bytes.to_vec(), hint)]
    }
}

fn main() -> io::Result<()> {
    let args: Vec<String> = std::env::args().collect();
    let mode = args[1].as_str();
    let name = &args[2];
    let n = |i: usize| args[i].parse::<u32>().unwrap();
    let mut decoder = DataDecoder(DataServiceConfig {
        packet_mode: n(3) == 1,
        data_unit_indicator: n(4) == 1,
        packet_id: n(5) as u8,
        app_domain: Domain(n(6) as u8),
        packet_len: n(7) as usize,
    });
    let raw = (0..args[12].len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&args[12][i..i + 2], 16).unwrap())
        .collect::<Vec<_>>();
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data)?;
    let mut wire = Vec::new();
    let mut output = Export::new(&mut wire, name, 3205000)?;
    for (i, packet) in data.chunks(728).enumerate() {
        if mode == "retune" && i == 1 {
            output.end(End::Normal)?;
            drop(output);
            output = Export::new(&mut wire, "file:other.bin", 6140000)?;
        }
        let seq = match mode {
            "gap" => Sequence::Frame(if i == 0 { 0 } else { i as u32 + 1 }),
            "observation" => Sequence::Observation(i as u32),
            "restart" => Sequence::Frame(0),
            _ => Sequence::Frame(i as u32),
        };
        let frame = RawFrame {
            stream: packet,
            crc_ok_hint: false,
            service_id: if mode == "switch" && i > 0 {
                0x123456
            } else {
                n(8)
            },
            short_id: n(9) as u8,
            part_a: n(10),
            part_b: n(11),
            type5_data: &raw,
            label: if mode == "change" && i > 0 {
                "new"
            } else {
                "시험"
            },
            seq,
            rx_time_us: (mode == "change").then_some(73000000),
            robustness: (mode == "change").then_some(2),
            snr_cdb: (mode == "change").then_some(1050),
            from_file: true,
        };
        if mode == "stop" && i == 1 {
            decoder.0.packet_mode = false;
        }
        let observer = (mode != "off").then_some(&mut output);
        let (events, status) = dispatch(&mut decoder, frame, observer);
        assert_eq!(events.len(), 1);
        assert_eq!(events[0].0, packet);
        assert!(!events[0].1);
        if mode == "malformed" && packet.len() != 728 {
            assert!(status.is_err());
        } else {
            status?;
        }
        if mode == "restart" {
            output.end(End::Disconnect)?;
        }
    }
    output.end(End::Normal)?;
    io::stdout().write_all(&wire)
}
