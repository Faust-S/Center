import ssl
import socket
from concurrent.futures import ThreadPoolExecutor

ENDPOINTS=(("GIGACHAT_OAUTH","ngw.devices.sberbank.ru",9443),("GIGACHAT_CHAT","api.giga.chat",443))

def probe(endpoint):
    label, host, port=endpoint
    try:
        context=ssl.create_default_context()
        with socket.create_connection((host,port),timeout=6) as raw:
            with context.wrap_socket(raw,server_hostname=host):
                return label,"TLS_VERIFIED"
    except ssl.SSLCertVerificationError:
        return label,"TLS_CERTIFICATE_REJECTED"
    except socket.gaierror:
        return label,"DNS_UNAVAILABLE"
    except TimeoutError:
        return label,"TIMEOUT"
    except ssl.SSLError:
        return label,"TLS_NEGOTIATION_FAILED"
    except OSError:
        return label,"TCP_UNAVAILABLE"

with ThreadPoolExecutor(max_workers=2) as pool:
    for label,code in pool.map(probe,ENDPOINTS):
        print(label+"="+code,flush=True)
print("HTTP_AUTH_OR_MODEL_REQUEST=NOT_SENT")
print("CERTIFICATE_STORE_CHANGE=NOT_PERFORMED")
