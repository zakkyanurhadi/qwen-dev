import re
from django.http import HttpRequest

MOBILE_USER_AGENT_PATTERNS = [
    r'Android.*Mobile', r'iPhone', r'iPod', r'Windows Phone', 
    r'IEMobile', r'Opera Mini', r'BB10', r'BlackBerry'
]

def is_mobile_request(request: HttpRequest) -> bool:
    """Check if request is from mobile device based on User-Agent"""
    if not hasattr(request, 'META'):
        return False

    user_agent = request.META.get('HTTP_USER_AGENT', '').lower()

    # Also check for mobile query param
    if request.GET.get('mobile') == '1':
        return True
    if request.GET.get('desktop') == '1':
        return False

    # Check User-Agent patterns
    for pattern in MOBILE_USER_AGENT_PATTERNS:
        if re.search(pattern, user_agent, re.IGNORECASE):
            return True

    # Check HTTP headers
    if 'HTTP_X_OPERAMINI_PHONE_UA' in request.META:
        return True
    if 'HTTP_X_WAP_PROFILE' in request.META:
        return True

    # Check Accept header for WAP
    accept = request.META.get('HTTP_ACCEPT', '')
    if 'wap' in accept.lower():
        return True

    return False


def get_template_for_device(request: HttpRequest, mobile_template: str, desktop_template: str) -> str:
    """Return appropriate template based on device type"""
    if is_mobile_request(request):
        return mobile_template
    return desktop_template