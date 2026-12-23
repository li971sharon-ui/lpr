"""Generate private Compose settings. No network or credential checks are performed here."""
import argparse
import json
import os
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit


def safe_host(name):
    if not re.fullmatch(r'[A-Za-z0-9.-]+',name) or '..' in name:
        raise ValueError('Use a DNS hostname without a scheme or path.')
    return name.lower()


def configure(site,client_secret='',bind_secret=''):
    mode=site['mode']
    if mode not in ('entra','adfs','ldaps'):
        raise ValueError('Choose entra, adfs or ldaps')
    host=safe_host(site['host'])
    origin='https://'+host
    options=dict(PLATEWISE_HOST=host,PLATEWISE_IP=site['ip'],PLATEWISE_ADMINS=site['admins'],
        COMPANY_DOMAIN=safe_host(site['email_domain']),REVIEWER_GROUP=site['reviewer_group'],
        OIDC_CLIENT_ID=site['client_id'],IDENTITY_PROVIDER='oidc',
        OIDC_SCOPE='openid email profile',GROUP_CLAIM='groups')
    dex=None
    if mode=='entra':
        import uuid
        tenant=str(uuid.UUID(site['tenant']))
        options.update(IDENTITY_PROVIDER='entra-id',OIDC_ISSUER=f'https://login.microsoftonline.com/{tenant}/v2.0')
    elif mode=='adfs':
        issuer=site['issuer']
        parsed=urlsplit(issuer)
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
            raise ValueError('Set the exact HTTPS issuer from AD FS discovery.')
        options.update(OIDC_ISSUER=issuer,OIDC_SCOPE=site.get('scope','openid email profile'),
                       GROUP_CLAIM=site.get('groups_claim','groups'))
    else:
        if not bind_secret or not re.fullmatch(r'[A-Za-z0-9_-]{32,}',client_secret):
            raise ValueError('Supply bind.secret and a 32+ character random base64url client.secret without padding.')
        if safe_host(site['bridge_host'])==host:
            raise ValueError('Use separate login and application DNS names.')
        issuer='https://'+safe_host(site['bridge_host'])+'/dex'
        options.update(OIDC_ISSUER=issuer,OIDC_SCOPE='openid profile email groups',BRIDGE_HOST=site['bridge_host'])
        connector=dict(host=safe_host(site['dc'])+':636',insecureNoSSL=False,insecureSkipVerify=False,
            rootCA='/run/secrets/directory_ca',bindDN=site['bind_dn'],bindPW='$PLATEWISE_BIND',
            userSearch=dict(baseDN=site['users_dn'],filter='(&(objectCategory=person)(objectClass=user)(!(userAccountControl:1.2.840.113556.1.4.803:=2)))',
                username='userPrincipalName',idAttr='DN',emailAttr='mail',nameAttr='displayName'),
            groupSearch=dict(baseDN=site['groups_dn'],filter='(objectClass=group)',
                userMatchers=[dict(userAttr='DN',groupAttr='member')],nameAttr='cn'))
        dex=dict(issuer=issuer,storage=dict(type='sqlite3',config=dict(file='/var/dex/state.db')),
                 web=dict(http='127.0.0.1:5556'),enablePasswordDB=False,
                 staticClients=[dict(id=site['client_id'],secret=client_secret,name='Platewise',redirectURIs=[origin+'/oauth2/callback'])],
                 connectors=[dict(type='ldap',id='ad',name='Company Active Directory',config=connector)])
    import ipaddress
    address=ipaddress.IPv4Address(options['PLATEWISE_IP'])
    if not address.is_private or address.is_unspecified:
        raise ValueError('Bind to a specific private address.')
    for k,v in options.items():
        if not isinstance(v,str) or not v.strip() or any(c in v for c in ['\n','\r',"'","$",'#']):
            raise ValueError('Invalid setting '+k)
    return ''.join(f"{k}='{v}'\n" for k,v in options.items()),dex


def write_private(path,data):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'w') as f:
        f.write(data)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('settings',type=Path)
    args=parser.parse_args()
    site=json.loads(args.settings.read_text(encoding='utf-8'))
    here=Path(__file__).resolve().parent
    def read(key):
        return (here/key).read_text().rstrip('\r\n')
    ldaps=site['mode']=='ldaps'
    if ldaps and not (here/'client.secret').exists():
        write_private(here/'client.secret',secrets.token_urlsafe(32))
    if not read('client.secret').strip():
        raise SystemExit('Empty client secret.')
    config,bridge=configure(site,read('client.secret'),read('bind.secret') if ldaps else '')
    targets=[here/'.env']
    if ldaps:
        targets.append(here/'dex.secret')
    if any(p.exists() for p in targets):
        raise SystemExit('Existing configuration found. Back it up before replacing it.')
    if not (here/'cookie.secret').exists():
        write_private(here/'cookie.secret',secrets.token_urlsafe(32))
    if bridge:
        write_private(here/'dex.secret',json.dumps(bridge))
    write_private(here/'.env',config)
    print('Prepared private settings. Verify secret permissions, TLS trust and group access before deployment.')
