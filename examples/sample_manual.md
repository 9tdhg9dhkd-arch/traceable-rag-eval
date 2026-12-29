# Plasma Etcher Series-X Maintenance & Alarm Manual

## Section 1: Safety Interlocks

### 1.1 RF Generator Interlock (Alarm E-101) <!-- id: sec_e101 -->
- Applies To: ETCH-X200, ETCH-X300
- Revision: Rev 3.2

Alarm E-101 triggers when reflected RF power exceeds 45 W for more than 2.0 seconds during plasma ignition. Before resetting the RF generator, verify that the matching network capacitor home switch is closed and inspect coaxial cable J4 for loose shielding. Never bypass the interlock while chamber pressure is above 200 mTorr.

### 1.2 Chamber Door Vacuum Seal (Alarm E-108) <!-- id: sec_e108 -->
- Applies To: All Series-X Models
- Revision: Rev 3.2

Alarm E-108 indicates lid microswitch S2 failed to close within 5 seconds of clamp actuation. Inspect the Viton O-ring groove for particle contamination and wipe only with semiconductor-grade IPA. Maximum allowable leak-up rate after resealing is 1.5 mTorr/min.

## Section 2: Gas Delivery & Vacuum Subsystem

### 2.1 Mass Flow Controller Drift (Alarm E-204) <!-- id: sec_e204 -->
- Applies To: ETCH-X200
- Temp Range: 20-25 C

Alarm E-204 occurs when MFC-2 actual gas flow deviates by more than +/- 5% from setpoint for 10 consecutive seconds. Run zero-point calibration under full N2 purge at 0 sccm. If zero offset exceeds 0.8% full scale, replace the MFC-2 cartridge rather than adjusting software gain.

### 2.2 Turbo Pump Foreline Pressure Spike (Alarm E-309) <!-- id: sec_e309 -->
- Applies To: ETCH-X300
- Revision: Rev 3.2

Alarm E-309 fires when foreline Pirani gauge PG-1 reads above 350 mTorr while the turbo pump speed is above 20,000 RPM. Immediately isolate roughing valve V3, check dry pump exhaust backpressure (must stay below 15 kPa), and verify foreline purge flow is set to 2.0 slm N2.

## Section 3: Thermal Control & Chuck Maintenance

### 3.1 Electrostatic Chuck Helium Backside Leak (Alarm E-412) <!-- id: sec_e412 -->
- Applies To: ETCH-X200, ETCH-X300
- Temp Range: 15-60 C

Alarm E-412 triggers when backside helium flow exceeds 12.0 sccm at 8.0 Torr clamping pressure. Inspect the wafer edge exclusion ring for warpage and verify chuck clamping voltage is within 450 V +/- 15 V. If helium flow remains above 12.0 sccm with a clean dummy wafer, schedule ESC ceramic surface inspection.

### 3.2 Chiller Coolant Conductivity Spec <!-- id: sec_chiller -->
- Applies To: All Series-X Models

Deionized water coolant loop resistivity must remain above 2.0 MOhm-cm at 20 C. Replace the mixed-bed resin filter whenever resistivity drops below 2.0 MOhm-cm or differential pressure across filter F2 exceeds 80 kPa.
