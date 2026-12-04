#!/bin/sh
# usage: seg.sh RUN SEG
case "$2" in
 A) P="TC-AUTH-,TC-OTP-,TC-SETUP-,TC-SHOP-,TC-AU-,TC-AS-,TC-CAT-,TC-MENU-,TC-TBL-";;
 B) P="TC-ORD-,TC-CP-,TC-BILL-,TC-RV-,TC-HIS-,TC-CPL-,TC-REV-,TC-QR-,TC-SEC-";;
 C) P="TC-UI-,TC-RESP-,TC-RVUI-,TC-QRUI-,TC-CPUI-,TC-RVWUI-";;
 D) P="TC-PAYCFG-,TC-PAY-,TC-PAYAUTO-,TC-PAYUI-";;
 E) P="TC-SYS-,TC-PERF-";;
esac
python run.py "$P" seg_$1_$2.json | grep -v "Pass$"
