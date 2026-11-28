# Audio Sources & Licences — Ground Truth

Every in-game sound in the browser client (`src/ground_truth/web/app.js`) is **100% original procedural synthesis** generated at runtime via the Web Audio API (zero copyrighted samples, zero third-party downloads, zero white-noise static rain buffers):

| Sound | Synthesis Method | Licence |
|---|---|---|
| Quiet precinct room tone | Low-passed concrete air bed (35–145 Hz) + subtle 60 Hz / 120 Hz fluorescent transformer hum | Original procedural Web Audio (project code, MIT) |
| Passing subway motif | Layered sub-bass tunnel rumble (34–90 Hz), Doppler-gliding bogie traction filter sweep, rhythmic rail-joint double clacks, and brief resonant metallic flange brake squeal; triggers randomly every 40–120 s (and physically sways the overhead interrogation lamp) | Original procedural Web Audio (project code, MIT) |
| UI tactile foley (typewriter ticks, evidence pin click, LIE stamp impact, dispatch chime) | Short damped sine/filtered transient synthesis synchronized to UI actions | Original procedural Web Audio (project code, MIT) |
| In-game cutscene soundtracks (`assets/video/{intro,twist,confession,wrong_suspect}.mp4`) | Synthesized offline with original numpy/scipy physical recipes and mastered to -14 LUFS / -1 dBTP | Original rendered soundtrack muxed inside MP4s |
