/*-
 * SPDX-License-Identifier: BSD-2-Clause
 *
 * Copyright (c) 2026 bs102
 */

/*
 * gif_rss: spread IPv4 packets received on gif(4) over the netisr threads.
 *
 * All packets of one tunnel share the outer addresses, so the NIC puts them on
 * a single RX queue and one CPU does all the work.  This module uses the input
 * hook meant for ng_gif(4): it hashes the inner IPv4 header and queues the
 * packet to a netisr thread chosen by that hash.  Packets of one connection
 * always go to the same thread, which keeps them in order.
 *
 * Needs net.isr.maxthreads > 1 (loader tunable).  net.isr.dispatch can stay
 * "direct", so other traffic is not affected.
 *
 * The module cannot be unloaded: gif_input() reads the hook pointer without
 * synchronization, so clearing it on a running system is not safe.  Set
 * net.gif_rss.enable=0 to restore the normal behavior.
 */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/counter.h>
#include <sys/hash.h>
#include <sys/kernel.h>
#include <sys/libkern.h>
#include <sys/mbuf.h>
#include <sys/module.h>
#include <sys/socket.h>
#include <sys/sysctl.h>

#include <net/if.h>
#include <net/if_var.h>
#include <net/netisr.h>
#include <netinet/in.h>
#include <netinet/ip.h>

extern void (*ng_gif_input_p)(struct ifnet *ifp, struct mbuf **mp, int af);

SYSCTL_NODE(_net, OID_AUTO, gif_rss, CTLFLAG_RW | CTLFLAG_MPSAFE, 0,
    "Spread gif(4) input over netisr threads");

static int gif_rss_enable = 1;
SYSCTL_INT(_net_gif_rss, OID_AUTO, enable, CTLFLAG_RWTUN, &gif_rss_enable, 0,
    "Spread inner IPv4 packets over the netisr threads");

static COUNTER_U64_DEFINE_EARLY(gif_rss_queued);
SYSCTL_COUNTER_U64(_net_gif_rss, OID_AUTO, queued, CTLFLAG_RD,
    &gif_rss_queued, "Packets handed to a netisr thread");

static COUNTER_U64_DEFINE_EARLY(gif_rss_dropped);
SYSCTL_COUNTER_U64(_net_gif_rss, OID_AUTO, dropped, CTLFLAG_RD,
    &gif_rss_dropped, "Packets dropped because the netisr queue was full");

static uint32_t gif_rss_seed;

/* Called by gif_input() in the network epoch, with the inner header first. */
static void
gif_rss_input(struct ifnet *ifp, struct mbuf **mp, int af)
{
	struct mbuf *m = *mp;
	const struct ip *ip;
	uint32_t key[4];
	int hlen, len;

	if (af != AF_INET || gif_rss_enable == 0 || netisr_get_cpucount() < 2)
		return;

	/* gif_input() made the basic IPv4 header contiguous. */
	ip = mtod(m, const struct ip *);
	hlen = ip->ip_hl << 2;
	if (ip->ip_v != IPVERSION || hlen < (int)sizeof(struct ip))
		return;		/* ip_input() will drop it */

	key[0] = ip->ip_src.s_addr;
	key[1] = ip->ip_dst.s_addr;
	key[2] = ip->ip_p;
	key[3] = 0;
	/* Only the first fragment has ports, so never use them for fragments. */
	if ((ip->ip_p == IPPROTO_TCP || ip->ip_p == IPPROTO_UDP) &&
	    (ip->ip_off & htons(IP_MF | IP_OFFMASK)) == 0 &&
	    m->m_pkthdr.len >= hlen + (int)sizeof(key[3]))
		m_copydata(m, hlen, sizeof(key[3]), (caddr_t)&key[3]);

	m->m_pkthdr.flowid = murmur3_32_hash32(key, nitems(key), gif_rss_seed);
	M_HASHTYPE_SET(m, M_HASHTYPE_OPAQUE_HASH);

	/*
	 * The rest is what gif_input() does, but always queueing.  It counts an
	 * input error when the hook takes the packet, so take that back.
	 */
	len = m->m_pkthdr.len;
	if_inc_counter(ifp, IFCOUNTER_IERRORS, -1);
	if_inc_counter(ifp, IFCOUNTER_IPACKETS, 1);
	if_inc_counter(ifp, IFCOUNTER_IBYTES, len);
	M_SETFIB(m, if_getfib(ifp));
	*mp = NULL;
	if (netisr_queue(NETISR_IP, m) == 0)
		counter_u64_add(gif_rss_queued, 1);
	else
		counter_u64_add(gif_rss_dropped, 1);
}

static int
gif_rss_modevent(module_t mod, int type, void *arg)
{

	switch (type) {
	case MOD_LOAD:
		if (netisr_get_cpucount() < 2)
			printf("gif_rss: only one netisr thread, doing nothing;"
			    " set net.isr.maxthreads in loader.conf\n");
		gif_rss_seed = arc4random();
		if (!atomic_cmpset_ptr((volatile uintptr_t *)&ng_gif_input_p,
		    (uintptr_t)NULL, (uintptr_t)gif_rss_input)) {
			printf("gif_rss: the gif input hook is in use\n");
			return (EBUSY);
		}
		return (0);
	case MOD_QUIESCE:
	case MOD_UNLOAD:
		return (EBUSY);
	case MOD_SHUTDOWN:
		return (0);
	default:
		return (EOPNOTSUPP);
	}
}

static moduledata_t gif_rss_mod = {
	"gif_rss",
	gif_rss_modevent,
	NULL
};

DECLARE_MODULE(gif_rss, gif_rss_mod, SI_SUB_PSEUDO, SI_ORDER_ANY);
MODULE_VERSION(gif_rss, 1);
