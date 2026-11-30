"""Read the built EXE's actual RT_MANIFEST without executing or loading imports."""
import ctypes
import os
import xml.etree.ElementTree as ET

NS = '{urn:schemas-microsoft-com:asm.v1}'
MAX_MANIFEST = 65536
IDENTITY = {
    'type': 'win32',
    'name': 'Microsoft.Windows.Common-Controls',
    'version': '6.0.0.0',
    'processorArchitecture': '*',
    'publicKeyToken': '6595b64144ccf1df',
    'language': '*',
}


def common_controls_manifest(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_MANIFEST:
        return False
    try:
        if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
            text = raw.decode('utf-16')
        else:
            text = raw.decode('utf-8-sig')
        text = text.rstrip('\0')
        if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
            return False
        root = ET.fromstring(text)
        if root.tag != NS+'assembly' or root.get('manifestVersion') != '1.0':
            return False
        identities = root.findall(f'{NS}dependency/{NS}dependentAssembly/{NS}assemblyIdentity')
        matches = [item for item in identities if item.get('name') == IDENTITY['name']]
        return len(matches) == 1 and all(matches[0].get(k) == v for k, v in IDENTITY.items())
    except (UnicodeError, ET.ParseError, ValueError):
        return False


def read_manifest_resource(path):
    if os.name != 'nt':
        raise OSError('Windows resource API required')
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD]
    kernel.LoadLibraryExW.restype = wintypes.HMODULE
    kernel.FindResourceW.argtypes = [wintypes.HMODULE, ctypes.c_void_p, ctypes.c_void_p]
    kernel.FindResourceW.restype = wintypes.HRSRC
    kernel.SizeofResource.argtypes = [wintypes.HMODULE, wintypes.HRSRC]
    kernel.SizeofResource.restype = wintypes.DWORD
    kernel.LoadResource.argtypes = [wintypes.HMODULE, wintypes.HRSRC]
    kernel.LoadResource.restype = wintypes.HGLOBAL
    kernel.LockResource.argtypes = [wintypes.HGLOBAL]
    kernel.LockResource.restype = ctypes.c_void_p
    kernel.FreeLibrary.argtypes = [wintypes.HMODULE]
    kernel.FreeLibrary.restype = wintypes.BOOL

    # DATAFILE | IMAGE_RESOURCE: no executable initialization or static imports.
    module = kernel.LoadLibraryExW(str(path.resolve(strict=True)), None, 0x22)
    if not module:
        raise OSError('resource_mapping_failed')
    try:
        resource = kernel.FindResourceW(module, ctypes.c_void_p(1), ctypes.c_void_p(24))
        if not resource:
            raise OSError('manifest_resource_missing')
        size = kernel.SizeofResource(module, resource)
        if not 1 <= size <= MAX_MANIFEST:
            raise OSError('manifest_resource_size')
        handle = kernel.LoadResource(module, resource)
        if not handle:
            raise OSError('manifest_resource_load')
        address = kernel.LockResource(handle)
        if not address:
            raise OSError('manifest_resource_lock')
        return ctypes.string_at(address, size)
    finally:
        if not kernel.FreeLibrary(module):
            raise OSError('resource_mapping_cleanup')


def executable_has_common_controls(path):
    try:
        return common_controls_manifest(read_manifest_resource(path))
    except (OSError, ValueError, AttributeError):
        return False
