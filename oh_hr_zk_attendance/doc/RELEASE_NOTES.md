## Module <hr_biometric_attendance>

#### 05.10.2026
#### Version 20.0.1.0.0
#### ADD

- Initial commit for HR Biometric Device Integration

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Check-out punches are recorded again.
- Punch times are converted with a new per-device timezone instead of the timezone of whoever runs the import.
- All devices are downloaded, not only the first; a device is always re-enabled after a download, even on error.
- One failing punch or device no longer stops the whole import.
- Fingerprint templates are matched per employee and device.
- Clearing attendance data deletes only that device's logs.
##### UPDT
- Security: device passwords, wizards and fingerprints are for attendance managers; officers can only read devices and logs.
- The scheduled download is created inactive; enable it in the settings.
- Licence changed from AGPL-3 to LGPL-3, matching the file headers and the rest of the suite.
- The pyzk library is declared as a dependency (install it with pip).
##### ADD
- Device timezone field and a multi-company rule for device logs.
