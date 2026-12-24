"""Build a private workbook in a short-lived directory. No client data goes to a cloud service."""
import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
import subprocess
import tempfile

from .models import FOUNDERS, COMMISSION, RESERVE


def payload(data):
    return {
        'month':data['end'], 'founders':list(FOUNDERS.items()),'commission':COMMISSION,'reserve':RESERVE,
        'Clients':[[c['company'].pk,c['company'].name] for c in data['clients']],
        'Invoices':[[i.pk,i.client.pk,i.issued,i.label,i.due,i.amount,i.tax] for i in data['bills']],
        'Receipts':[[f'P{p.pk}',p.invoice_id,p.received,p.reference,p.amount,'Verified' if p.verified else 'Rejected' if p.rejected else 'Pending'] for p in data['receipts']],
        'Entries':[[f'E{e.pk}',e.date,e.kind,e.party,e.reference,e.amount,e.credit,e.status,e.paid,
                    e.company_id,e.category,None if e.ended else e.renewal,e.notes] for e in data['entries']],
        'Bank':[[s.date,s.reference,s.amount,f'E{s.entry_id}' if s.entry_id else f'P{s.payment_id}' if s.payment_id else None] for s in data['bank']],
    }


def encode(value):
    if isinstance(value,date):
        return (value-date(1899,12,30)).days
    if isinstance(value,Decimal):
        return float(value)
    raise TypeError('Unsupported finance data')


def workbook(data):
    runtime = Path(os.environ.get('HALCAN_NODE_RUNTIME',Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node'))
    with tempfile.TemporaryDirectory(prefix='halcan-finance-') as tmp:
        root = Path(tmp)
        (root/'node_modules').symlink_to(runtime/'node_modules',target_is_directory=True)
        (root/'build.mjs').write_bytes(Path(__file__).with_name('workbook.mjs').read_bytes())
        subprocess.run([runtime/'bin/node','build.mjs'],cwd=root,input=json.dumps(payload(data),default=encode),
                       capture_output=True,text=True,timeout=90,check=True)
        return (root/'Halcan-Finance.xlsx').read_bytes()
