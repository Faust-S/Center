import base64
import hashlib
import ssl
import socket
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SOURCE="https://gu-st.ru/content/lending/russian_trusted_root_ca_pem.crt"
ENDPOINTS=(("GIGACHAT_OAUTH","ngw.devices.sberbank.ru",9443),("GIGACHAT_CHAT","api.giga.chat",443))

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def read_root():
    opener=urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(SOURCE,timeout=15) as response:
            if response.geturl()!=SOURCE or response.status!=200:
                return "SOURCE_SCOPE_MISMATCH",None,None
            raw=response.read(8193)
    except urllib.error.HTTPError:
        return "SOURCE_HTTP_REJECTED",None,None
    except urllib.error.URLError as exc:
        return ("SOURCE_CERTIFICATE_REJECTED" if isinstance(exc.reason,ssl.SSLCertVerificationError)
                else "SOURCE_UNREACHABLE"),None,None
    except OSError:
        return "SOURCE_UNREACHABLE",None,None
    try:
        pem=raw.decode("ascii").strip()
        if (not 0<len(raw)<=8192 or pem.count("-----BEGIN CERTIFICATE-----")!=1
                or pem.count("-----END CERTIFICATE-----")!=1):
            return "SOURCE_CONTENT_REJECTED",None,None
        der=ssl.PEM_cert_to_DER_cert(pem)
        if not 300<=len(der)<=4096:
            return "SOURCE_CONTENT_REJECTED",None,None
        scoped=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        scoped.load_verify_locations(cadata=pem)
        if scoped.cert_store_stats()!={"x509":1,"crl":0,"x509_ca":1}:
            return "SOURCE_CONTENT_REJECTED",None,None
        assert scoped.verify_mode==ssl.CERT_REQUIRED and scoped.check_hostname
    except (UnicodeError,ValueError,ssl.SSLError):
        return "SOURCE_CONTENT_REJECTED",None,None
    return "SOURCE_VERIFIED_HTTPS",scoped,der

def verified(context,endpoint):
    label,host,port=endpoint
    try:
        with socket.create_connection((host,port),timeout=6) as raw:
            with context.wrap_socket(raw,server_hostname=host):
                return label,"TLS_VERIFIED"
    except ssl.SSLCertVerificationError as exc:
        return label,{20:"UNTRUSTED_ISSUER",21:"UNTRUSTED_ISSUER",19:"UNTRUSTED_ISSUER",
                     62:"HOSTNAME_MISMATCH",10:"CERTIFICATE_EXPIRED"}.get(exc.verify_code,"TLS_CERTIFICATE_REJECTED")
    except socket.gaierror: return label,"DNS_UNAVAILABLE"
    except TimeoutError: return label,"TIMEOUT"
    except ssl.SSLError: return label,"TLS_NEGOTIATION_FAILED"
    except OSError: return label,"TCP_UNAVAILABLE"

def main():
    status,scoped,der=read_root()
    print("GIGACHAT_CA_SOURCE="+status,flush=True)
    if scoped is not None:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda e:verified(scoped,e),ENDPOINTS))
        for label,code in results:
            print(label+"="+code,flush=True)
        if all(code=="TLS_VERIFIED" for _,code in results):
            # Public vendor CA, never session or server data. Only emit a
            # certificate successfully usable for both fixed names.
            print("GIGACHAT_CA_DER_SHA256="+hashlib.sha256(der).hexdigest(),flush=True)
            print("GIGACHAT_CA_PUBLIC_DER_B64="+base64.b64encode(der).decode("ascii"),flush=True)
    print("HTTP_AUTH_OR_MODEL_REQUEST=NOT_SENT")
    print("CERTIFICATE_STORE_CHANGE=NOT_PERFORMED")

if __name__=="__main__":
    main()
