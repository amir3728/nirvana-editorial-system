"""One-time, read-only WordPress capability inspection; no credentials logged."""
import editorial as e
user=e.wp('/users/me?context=edit')
caps=user.get('capabilities',{})
print('CAPABILITIES:',{k:bool(caps.get(k)) for k in ('activate_plugins','install_plugins','edit_plugins','manage_options')})
try:
    plugins=e.wp('/plugins?per_page=100')
    if not isinstance(plugins,list): raise e.Stop('Unexpected plugin list')
    print('PLUGINS:', [{'plugin':p.get('plugin'),'status':p.get('status')} for p in plugins])
except e.Stop as error:
    print('PLUGIN LIST UNAVAILABLE:',str(error))
