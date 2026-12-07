# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2026-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Cybrosys Techno Solutions(<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#############################################################################
import base64
import binascii
import datetime
import logging
import threading
from threading import Thread
import time
import pytz

from odoo.addons.base.models.res_partner import _tz_get
from odoo import _, api, fields, models
from odoo.modules.registry import Registry
from odoo.exceptions import UserError, ValidationError

live_capture_thread = None
_logger = logging.getLogger(__name__)
try:
    from zk import ZK
except ImportError:
    _logger.error("Please Install pyzk library.")


class BiometricDeviceDetails(models.Model):
    """Model for configuring and connecting the biometric device with Odoo."""
    _name = 'biometric.device.details'
    _description = 'Biometric Device Details'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(required=True, help='Name of the Biometric Device')
    device_ip = fields.Char(string='Device IP', required=True,
                            help='The IP address of the Device')
    port_number = fields.Integer(string='Port Number', required=True,
                                 help="The Port Number of the Device")
    address_id = fields.Many2one('res.partner', string='Working Address',
                                 help='Working address of the partner')
    is_live_capture = fields.Boolean('Live Capturing',
                                     help="if enabled, gets the live capture "
                                          "from the device",
                                     readonly=True)
    company_id = fields.Many2one('res.company', string='Company',
                                 help="Name of the Company",
                                 default=lambda self: self.env.company)
    stopwatch_time = fields.Float('Stopwatch timer',
                                  help='Time from Live capture enabled')
    device_name = fields.Char(string='Device Name', readonly=True,
                              help='Name of the Device')
    device_firmware = fields.Char(string='Device Firmware Version',
                                  readonly=True, help='Device Firmware')
    device_serial_no = fields.Char(string='Device Serial No', readonly=True,
                                   help='Serial No of the Device')
    device_platform = fields.Char(string='Device Platform', readonly=True,
                                  help='Platform of the Device')
    device_mac = fields.Char(string='Device Mac ID', readonly=True,
                             help='Mac ID of the Device')
    live_capture_start_time = fields.Datetime('Live Capture Time',
                                              help='The Time When Live '
                                                   'Capture Enabled')
    device_tz = fields.Selection(
        _tz_get, string='Device Timezone',
        default=lambda self: self.env.user.tz or 'UTC',
        help="Timezone the device clock runs in. Punch times are converted "
             "from this timezone to UTC (not the timezone of whoever runs "
             "the import or the scheduled job).")
    device_password = fields.Integer(string='Password',
                                     groups='hr_attendance.group_hr_attendance_manager',
                                     help='Enter the device password')

    def _device_time_to_utc(self, device_dt):
        """Convert a naive device timestamp to a naive UTC datetime."""
        self.ensure_one()
        local_tz = pytz.timezone(self.device_tz or 'UTC')
        # is_dst=False: never raise on ambiguous/non-existent DST times.
        local_dt = local_tz.localize(device_dt, is_dst=False)
        return local_dt.astimezone(pytz.utc).replace(tzinfo=None)

    def device_connect(self, zk):
        """Function for connecting the device with Odoo"""
        try:
            conn = zk.connect()
            return conn
        except Exception:
            return False

    def action_test_connection(self):
        """Checking the connection status"""
        try:
            ZK
        except NameError:
            raise UserError(_("Please install pyzk library with 'pip3 install pyzk'."))
        zk = ZK(self.device_ip, port=self.port_number, timeout=30,
                password=self.device_password, ommit_ping=False)
        try:
            if zk.connect():
                zk.test_voice(index=0)
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'message': 'Successfully Connected',
                        'type': 'success',
                        'sticky': False
                    }
                }

        except Exception as error:
            raise ValidationError(f'{error}')

    def action_clear_attendance(self):
        """Method to clear record from the zk.machine.attendance model and
        from the device"""
        for info in self:
            try:
                machine_ip = info.device_ip
                zk_port = info.port_number
                try:
                    # Connecting with the device
                    zk = ZK(machine_ip, port=zk_port, timeout=30,
                            password=info.device_password, force_udp=False, ommit_ping=False)
                except NameError:
                    raise UserError(_(
                        "Please install it with 'pip3 install pyzk'."))
                conn = self.device_connect(zk)
                if conn:
                    conn.enable_device()
                    clear_data = zk.get_attendance()
                    if clear_data:
                        # Clearing data in the device
                        conn.clear_attendance()
                        # Clearing data from attendance log
                        # Only this device's logs (same address and company),
                        # not every device's attendance log.
                        self.env['zk.machine.attendance'].search([
                            ('address_id', '=', info.address_id.id),
                            ('company_id', '=', info.company_id.id),
                        ]).unlink()
                        current_time = fields.Datetime.now().strftime(
                            '%Y-%m-%d %H:%M:%S')
                        message = (f'Attendances Are cleared from the Device on'
                                   f' {current_time} By {self.env.user.name}')
                        info.message_post(body=message)
                        conn.disconnect()
                    else:
                        raise UserError(
                            _('Unable to clear Attendance log.Are you sure '
                              'attendance log is not empty.'))
                else:
                    raise UserError(
                        _('Unable to connect to Attendance Device. Please use '
                          'Test Connection button to verify.'))
            except Exception as error:
                raise ValidationError(f'{error}')

    def action_download_attendance(self):
        """Function to download attendance records from the device"""
        _logger.info("++++++++++++Cron Executed++++++++++++++++++++++")
        zk_attendance = self.env['zk.machine.attendance']
        hr_attendance = self.env['hr.attendance']
        for info in self:
            machine_ip = info.device_ip
            zk_port = info.port_number
            try:
                # Connecting with the device with the ip and port provided
                zk = ZK(machine_ip, port=zk_port, timeout=15,
                        password=info.device_password,
                        force_udp=False, ommit_ping=False)
            except NameError:
                raise UserError(
                    _("Pyzk module not Found. Please install it"
                      "with 'pip3 install pyzk'."))
            conn = self.device_connect(zk)
            if not conn:
                raise UserError(_("Please Check the Connection"))
            try:
                info.get_device_information(zk_conn=conn)
            except Exception as e:
                _logger.warning("Could not fetch device details: %s", e)
            # Lock the device while reading, and always unlock it again so
            # employees can keep punching even if the import fails.
            conn.disable_device()
            try:
                info.get_all_users()
                info.action_set_timezone()
                user = conn.get_users()
                info._sync_fingerprints(conn, user)
                attendance = conn.get_attendance()
                if not attendance:
                    zk.test_voice(index=4)
                    raise UserError(_('Unable to get the attendance log, please'
                                      ' try again later.'))
                attendance = sorted(
                    attendance,
                    key=lambda a: getattr(a, 'timestamp', None) or datetime.datetime.min
                )
                users_by_id = {u.user_id: u for u in user}
                for each in attendance:
                    device_user = users_by_id.get(each.user_id)
                    if not device_user:
                        continue
                    atten_dt = info._device_time_to_utc(each.timestamp)
                    atten_time = fields.Datetime.to_string(atten_dt)
                    employee = self.env['hr.employee'].search(
                        [('device_id_num', '=', each.user_id),
                         ('company_id', '=', info.company_id.id)], limit=1)
                    if employee and zk_attendance.search_count(
                            [('device_id_num', '=', each.user_id),
                             ('punching_time', '=', atten_time),
                             ('company_id', '=', info.company_id.id)]):
                        continue
                    if not employee:
                        employee = self.env['hr.employee'].create({
                            'device_id_num': each.user_id,
                            'device_id': info.id,
                            'name': device_user.name,
                            'company_id': info.company_id.id,
                        })
                    zk_attendance.create({
                        'employee_id': employee.id,
                        'device_id_num': each.user_id,
                        'attendance_type': str(each.status),
                        'punch_type': str(each.punch),
                        'punching_time': atten_time,
                        'address_id': info.address_id.id,
                        'company_id': info.company_id.id,
                    })
                    info._sync_hr_attendance(employee, each.punch, atten_dt)
                if not info.is_live_capture:
                    current_time = fields.Datetime.now().strftime(
                        '%Y-%m-%d %H:%M:%S')
                    message = (f'Downloaded data from the device on '
                               f'{current_time} by {self.env.user.name}')
                    info.message_post(body=message)
            finally:
                try:
                    conn.enable_device()
                    conn.disconnect()
                except Exception as err:
                    _logger.warning("Could not release device %s: %s",
                                    info.name, err)
        return True

    def _sync_fingerprints(self, conn, device_users):
        """Copy the device's fingerprint templates to the matching employees
        of this device's company."""
        self.ensure_one()
        fingers = conn.get_templates()
        for use in device_users:
            employee = self.env['hr.employee'].search(
                [('device_id_num', '=', use.user_id),
                 ('company_id', '=', self.company_id.id)], limit=1)
            if not employee:
                continue
            employee.device_id = self.id
            for finger in fingers:
                if finger.uid != use.uid:
                    continue
                templates = conn.get_user_template(uid=use.uid,
                                                   temp_id=finger.fid,
                                                   user_id=use.user_id)
                base64_data = base64.b64encode(
                    binascii.unhexlify(templates.template.hex())).decode('utf-8')
                # Only this employee's template for this finger.
                existing = employee.fingerprint_ids.filtered(
                    lambda f, fid=str(finger.fid): f.finger_id == fid)
                if existing:
                    existing.finger_template = base64_data
                else:
                    self.env['fingerprint.templates'].create({
                        'finger_template': base64_data,
                        'finger_id': finger.fid,
                        'employee_id': employee.id,
                        'filename': f'{employee.name}-finger-{finger.fid}'
                    })

    def _sync_hr_attendance(self, employee, punch, atten_dt):
        """Turn one device punch into an hr.attendance check-in/out. Runs in
        a savepoint so an invalid attendance (overlap, constraint) is rolled
        back on its own instead of being committed or breaking the import."""
        hr_attendance = self.env['hr.attendance']
        atten_time = fields.Datetime.to_string(atten_dt)
        try:
            with self.env.cr.savepoint():
                open_att = hr_attendance.search([
                    ('employee_id', '=', employee.id),
                    ('check_out', '=', False)
                ], order='check_in desc', limit=1)
                if punch == 0:  # check-in
                    if not open_att:
                        hr_attendance.create({
                            'employee_id': employee.id,
                            'check_in': atten_time,
                            'in_mode': 'technical',
                        })
                elif punch == 1:  # check-out
                    if open_att and atten_dt >= open_att.check_in:
                        open_att.write({
                            'check_out': atten_time,
                            'out_mode': 'technical',
                        })
                    elif not open_att:
                        hr_attendance.create({
                            'employee_id': employee.id,
                            'check_in': atten_time,
                            'check_out': atten_time,
                            'in_mode': 'technical',
                            'out_mode': 'technical',
                        })
        except Exception as err:
            _logger.warning(
                "Failed to sync hr.attendance for employee %s (%s): %s",
                employee.name, atten_time, err)

    def action_restart_device(self):
        """For restarting the device"""
        zk = ZK(self.device_ip, port=self.port_number, timeout=15,
                password=self.device_password,
                force_udp=False, ommit_ping=False)
        if self.device_connect(zk):
            if self.is_live_capture:
                self.action_stop_live_capture()
            self.device_connect(zk).restart()
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'message': 'Successfully Device Restarted',
                    'type': 'success',
                    'sticky': False
                }
            }
        else:
            raise UserError(_(
                "Please Check the Connection"))

    def schedule_attendance(self):
        """Schedule action for attendance downloading (cron: runs with sudo
        because the device password is restricted to attendance managers)."""
        for record in self.sudo().search([]):
            is_live = record.is_live_capture
            try:
                if is_live:
                    record.action_stop_live_capture()
                # One savepoint per device: a database error on one device
                # must not abort the import of the others.
                with self.env.cr.savepoint():
                    record.action_download_attendance()
            except (UserError, ValidationError, Exception) as e:
                _logger.warning(
                    "Biometric device '%s' (IP: %s) attendance download failed: %s",
                    record.name, record.device_ip, e,
                )
                try:
                    record.message_post(
                        body=_("Scheduled attendance download failed: %s") % str(e)
                    )
                except Exception:
                    pass
            finally:
                if is_live:
                    try:
                        record.action_live_capture()
                    except Exception as live_err:
                        _logger.warning(
                            "Could not restart live capture for device '%s': %s",
                            record.name, live_err,
                        )

    def action_live_capture(self):
        """ Enable Live capture With Thread"""
        for info in self:
            machine_ip = info.device_ip
            zk_port = info.port_number
            password = info.device_password
            try:
                info.is_live_capture = True
                info.action_set_timezone()
                instance = ZKBioAttendance(machine_ip, zk_port, password, info)
                global live_capture_thread
                live_capture_thread = instance
                live_capture_thread.start()
                info.live_capture_start_time = fields.Datetime.now()
                return {
                    'type': 'ir.actions.client',
                    'tag': 'reload',
                }
            except NameError:
                raise UserError(_(
                    "Please install it with 'pip3 install pyzk'."))

    def action_stop_live_capture(self):
        """Function to stop Live capture"""
        try:
            self.is_live_capture = False
            if live_capture_thread:
                live_capture_thread.stop()
            return {
                'type': 'ir.actions.client',
                'tag': 'reload',
            }
        except NameError:
            raise UserError(_(
                "Please install it with 'pip3 install pyzk'."))

    def action_set_timezone(self):
        """Function to set user's timezone to device"""
        for info in self:
            machine_ip = info.device_ip
            zk_port = info.port_number
            try:
                # Connecting with the device with the ip and port provided
                zk = ZK(machine_ip, port=zk_port, timeout=15,
                        password=info.device_password,
                        force_udp=False, ommit_ping=False)
            except NameError:
                raise UserError(
                    _("Pyzk module not Found. Please install it"
                      "with 'pip3 install pyzk'."))
            conn = self.device_connect(zk)
            if conn:
                user_tz = self.device_tz or 'UTC'
                user_timezone_time = pytz.utc.localize(fields.Datetime.now())
                user_timezone_time = user_timezone_time.astimezone(
                    pytz.timezone(user_tz))
                conn.set_time(user_timezone_time)
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'message': 'Successfully Set the Time',
                        'type': 'success',
                        'sticky': False
                    }
                }
            else:
                raise UserError(_(
                    "Please Check the Connection"))

    def get_all_users(self):
        """Function to get all user's details"""
        for info in self:
            machine_ip = info.device_ip
            zk_port = info.port_number
            try:
                # Connecting with the device with the ip and port provided
                zk = ZK(machine_ip, port=zk_port, timeout=15,
                        password=info.device_password,
                        force_udp=False, ommit_ping=False)
            except NameError:
                raise UserError(
                    _("Pyzk module not Found. Please install it"
                      "with 'pip3 install pyzk'."))
            conn = self.device_connect(zk)
            if conn:
                users = conn.get_users()
                for user in users:
                    employee = self.env['hr.employee'].search(
                        [('device_id_num', '=', user.user_id),
                         ('device_id', '=', info.id)])
                    if employee:
                        employee.write({
                            'name': user.name,
                        })
                    else:
                        self.env['hr.employee'].create({
                            'name': user.name,
                            'device_id_num': user.user_id,
                            'device_id': info.id,
                        })
            else:
                raise UserError(_(
                    "Please Check the Connection"))

    def set_user(self, employee_id):
        """Function to create or update users"""
        for info in self:
            machine_ip = info.device_ip
            zk_port = info.port_number
            employee = self.env['hr.employee'].browse(int(employee_id))
            try:
                # Connecting with the device with the ip and port provided
                zk = ZK(machine_ip, port=zk_port, timeout=15,
                        password=info.device_password,
                        force_udp=False, ommit_ping=False)
            except NameError:
                raise UserError(
                    _("Pyzk module not Found. Please install it"
                      "with 'pip3 install pyzk'."))
            conn = self.device_connect(zk)
            if conn:
                last_user = conn.get_users()[-1]
                privilege = 0
                password = ''
                group_id = ''
                card = 0
                conn.enable_device()
                conn.disable_device()
                try:
                    uids = [user.uid for user in conn.get_users()]
                    candidate_uid = last_user.uid + 1
                    while candidate_uid in uids:
                        candidate_uid += 1
                    conn.set_user(candidate_uid, employee.name, privilege,
                                  password, group_id, str(candidate_uid), card)
                except Exception as e:
                    _logger.info(e)
                    raise ValidationError(
                        _(" Here is the user information:\n"
                          "uid: %s\n"
                          "name: %s\n"
                          "privilege: %s\n"
                          "password: %s\n"
                          "group_id: %s\n"
                          "user_id: %s\n"
                          "Here is the debugging information:\n%s\n"
                          "Try Restarting the device")
                        % (candidate_uid, employee.name, privilege, password,
                           group_id, str(candidate_uid), e))
                conn.enable_device()
                if conn.get_users()[-1].name in employee.name:
                    employee.write({
                        'device_id': info.id,
                        'device_id_num': conn.get_users()[-1].user_id
                    })
                    current_time = fields.Datetime.now().strftime(
                        '%Y-%m-%d %H:%M:%S')
                    message = (f'New User {employee.name} Created on '
                               f'{current_time} by {self.env.user.name}')
                    info.message_post(body=message)
            else:
                raise UserError(_(
                    "Please Check the Connection"))

    def delete_user(self, employee_id, employee_user_selection):
        """Function to Delete a user"""
        for info in self:
            machine_ip = info.device_ip
            zk_port = info.port_number
            try:
                # Connecting with the device with the ip and port provided
                zk = ZK(machine_ip, port=zk_port, timeout=15,
                        password=info.device_password,
                        force_udp=False, ommit_ping=False)
            except NameError:
                raise UserError(
                    _("Pyzk module not Found. Please install it"
                      "with 'pip3 install pyzk'."))
            conn = self.device_connect(zk)
            if conn:
                employee = self.env['hr.employee'].browse(int(employee_id))
                employee_name = employee.name
                conn.delete_user(uid=None, user_id=employee.device_id_num)
                employee.write({
                    'device_id_num': False,
                    'device_id': False
                })
                employee.fingerprint_ids.unlink()
                if employee_user_selection == 'both_device':
                    employee.unlink()
                current_time = fields.Datetime.now().strftime(
                    '%Y-%m-%d %H:%M:%S')
                message = (f'Deleted User {employee_name} on '
                           f'{current_time} by {self.env.user.name}')
                info.message_post(body=message)
            else:
                raise UserError(_(
                    "Please Check the Connection"))

    def update_user(self, employee_id):
        """Function to Update a user"""
        for info in self:
            machine_ip = info.device_ip
            zk_port = info.port_number
            try:
                # Connecting with the device with the ip and port provided
                zk = ZK(machine_ip, port=zk_port, timeout=15,
                        password=info.device_password,
                        force_udp=False, ommit_ping=False)
            except NameError:
                raise UserError(
                    _("Pyzk module not Found. Please install it"
                      "with 'pip3 install pyzk'."))
            conn = self.device_connect(zk)
            if conn:
                conn.enable_device()
                conn.disable_device()
                employee = self.env['hr.employee'].browse(int(employee_id))
                for line in conn.get_users():
                    if line.user_id == employee.device_id_num:
                        privilege = 0
                        password = ''
                        group_id = ''
                        user_id = employee.device_id_num
                        card = 0
                        conn.set_user(line.uid, employee.name, privilege,
                                      password, group_id, user_id, card)
                        conn.enable_device()
                        return {
                            'type': 'ir.actions.client',
                            'tag': 'display_notification',
                            'params': {
                                'message': 'Successfully Updated User',
                                'type': 'success',
                                'sticky': False
                            }
                        }
                else:
                    raise UserError(_(
                        "Please Check the Connection"))

    def get_device_information(self, zk_conn=None):
        """Gets device Information"""
        for info in self:
            conn = zk_conn
            if not conn:
                machine_ip = info.device_ip
                zk_port = info.port_number
                try:
                    # Connecting with the device with the ip and port provided
                    zk = ZK(machine_ip, port=zk_port, timeout=15,
                            password=info.device_password,
                            force_udp=False, ommit_ping=False)
                except NameError:
                    raise UserError(
                        _("Pyzk module not Found. Please install it"
                          "with 'pip3 install pyzk'."))
                conn = self.device_connect(zk)
            if conn:
                info.device_name = conn.get_device_name()
                info.device_firmware = conn.get_firmware_version()
                info.device_serial_no = conn.get_serialnumber()
                info.device_platform = conn.get_platform()
                info.device_mac = conn.get_mac()
            else:
                raise UserError(_(
                    "Please Check the Connection"))


class ZKBioAttendance(Thread):
    """
    Represents a thread for capturing live attendance data from a ZKTeco
    biometric device.

    Attributes: - machine_ip: The IP address of the ZKTeco biometric device.
    - port_no: The port number for communication with the ZKTeco biometric
    device. - conn: The connection object to the ZKTeco biometric device.

    Methods: - run(): Overrides the run method of the Thread class to capture
    live attendance data.
    """

    def __init__(self, machine_ip, port_no, password, record):
        """Function to Initialize the thread"""
        Thread.__init__(self)
        self.machine_ip = machine_ip
        self.port_no = port_no
        self.password = password
        self.record = record
        self.env = record.env
        self.stop_event = threading.Event()
        self.conn = None

        try:
            zk_device = ZK(
                machine_ip,
                port=port_no,
                timeout=5,
                password=password,
                force_udp=False,
                ommit_ping=False,
            )
            _logger.info("Connecting to biometric device at %s:%s...", machine_ip, port_no)
            conn = zk_device.connect()
            if conn:
                self.conn = conn
            else:
                raise UserError(_("Please Check the Connection"))
        except Exception as e:
            _logger.exception("Exception occurred during ZKBioAttendance initialization connection: %s", e)
            raise UserError(_("Please Check the Connection: %s") % e)

    def run(self):
        """Function to run the Thread"""
        while not self.stop_event.is_set():
            try:
                # If connection was closed or lost, reconnect
                if not self.conn:
                    _logger.info("No active connection. Reconnecting to biometric device at %s:%s...", self.machine_ip, self.port_no)
                    zk_device = ZK(
                        self.machine_ip,
                        port=self.port_no,
                        timeout=5,
                        password=self.password,
                        force_udp=False,
                        ommit_ping=False,
                    )
                    self.conn = zk_device.connect()

                if self.conn and not self.conn.end_live_capture:
                    for attendance in self.conn.live_capture(2000):
                        if self.stop_event.is_set():
                            break
                        if attendance is not None:
                            
                            # A real event occurred. Disconnect first to free the device connection
                            try:
                                self.conn.disconnect()
                            except Exception as e:
                                _logger.warning("Error disconnecting live capture connection: %s", e)
                            self.conn = None

                            # Process the captured event directly using Odoo models
                            self._data_live_capture(attendance)
                            
                            # Break the inner generator loop to reconnect and restart live capture
                            break
                            
                time.sleep(10)
            except Exception as e:
                _logger.exception("Exception inside Live Capture Thread loop: %s", e)
                if self.conn:
                    try:
                        self.conn.disconnect()
                    except Exception:
                        pass
                    self.conn = None
                self.env.cr.rollback()  # Rollback the current transaction
                time.sleep(5)

    def stop(self):
        """Stops the live capture and stops the thread"""
        self.stop_event.set()
        if self.conn:
            try:
                self.conn.end_live_capture = True
                self.conn.disconnect()
            except Exception as e:
                _logger.warning("Error disconnecting live capture connection on stop: %s", e)
            self.conn = None

    def _data_live_capture(self, attendance):
        """Process the real-time live capture attendance event"""
        with Registry(self.env.cr.dbname).cursor() as new_cr:
            new_env = api.Environment(new_cr, self.env.uid, self.env.context)
            try:
                zk_attendance = new_env['zk.machine.attendance']
                hr_attendance = new_env['hr.attendance']
                employee_model = new_env['hr.employee']
                record = self.record.with_env(new_env)
                
                # Convert timezone
                atten_dt = record._device_time_to_utc(attendance.timestamp)
                atten_time_str = fields.Datetime.to_string(atten_dt)
                
                # Search for Employee mapped to this device and company
                employee = employee_model.search([
                    ('device_id_num', '=', str(attendance.user_id)),
                    ('company_id', '=', record.company_id.id)
                ], limit=1)
                
                if not employee:
                    employee = employee_model.create({
                        'device_id_num': str(attendance.user_id),
                        'device_id': record.id,
                        'name': f"Unknown User {attendance.user_id}",
                        'company_id': record.company_id.id
                    })

                # Check if this exact punch is already recorded
                duplicate_atten_ids = zk_attendance.search([
                    ('device_id_num', '=', str(attendance.user_id)),
                    ('punching_time', '=', atten_time_str),
                    ('company_id', '=', record.company_id.id)
                ])
                
                if not duplicate_atten_ids:
                    # Create Attendance Analysis Record
                    zk_attendance.create({
                        'employee_id': employee.id,
                        'device_id_num': str(attendance.user_id),
                        'attendance_type': str(attendance.status),
                        'punch_type': str(attendance.punch),
                        'punching_time': atten_time_str,
                        'address_id': record.address_id.id,
                        'company_id': record.company_id.id
                    })
                    
                    # Manage HR Attendance check-in / check-out
                    att_var = hr_attendance.search([
                        ('employee_id', '=', employee.id),
                        ('check_out', '=', False)
                    ], order='check_in desc', limit=1)
                    
                    try:
                        if attendance.punch == 0:  # Check-in
                            if not att_var:
                                hr_attendance.create({
                                    'employee_id': employee.id,
                                    'check_in': atten_time_str,
                                    'in_mode': 'technical',
                                })
                        elif attendance.punch == 1:  # Check-out
                            if att_var and atten_dt >= att_var.check_in:
                                att_var.write({
                                    'check_out': atten_time_str,
                                    'out_mode': 'technical',
                                })
                            elif not att_var:
                                hr_attendance.create({
                                    'employee_id': employee.id,
                                    'check_in': atten_time_str,
                                    'check_out': atten_time_str,
                                    'in_mode': 'technical',
                                    'out_mode': 'technical',
                                })
                    except Exception as err:
                        _logger.warning(
                            "Failed to sync hr.attendance in live capture for %s (%s): %s",
                            employee.name, atten_time_str, err
                        )

                new_cr.commit()
            except Exception as e:
                new_cr.rollback()
                _logger.exception("Error executing direct save in live capture: %s", e)
