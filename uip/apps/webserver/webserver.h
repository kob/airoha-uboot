#ifndef __WEBSERVER_H__
#define __WEBSERVER_H__

#include "httpd.h"
#include "telnetd.h"

/* uIP stores one appstate per TCP connection.  Size and align it for the
 * largest application (telnetd needs ~1.3KB; httpd_state is smaller).
 * Without this, telnetd writes past the small httpd_state appstate and
 * overwrites neighbouring uip_conn entries.  httpd casts &appstate to
 * struct httpd_state* as before; the storage is a plain byte blob. */
union uip_appstate_u {
	void *align;
	struct telnetd_state telnetd;
};
typedef union uip_appstate_u uip_tcp_appstate_t;

/* UIP_APPCALL: the name of the application function. This function
   must return void and take no arguments (i.e., C type "void
   appfunc(void)"). */
#ifndef UIP_APPCALL
#define UIP_APPCALL     uip_app_dispatch
#endif

#endif /* __WEBSERVER_H__ */
