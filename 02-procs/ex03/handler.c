
#include "sigtour.h"

void handler(int signum)
{
	char value = signum % 255;
	write(write_fd, &value, 1);
}

int set_handler(struct sigaction *sig)
{
	if (!sig)
		return (-1);
	sig->sa_handler = handler;
	sigemptyset(&sig->sa_mask);
    sig->sa_flags = SA_RESTART;
	sigaction(SIGINT, sig, NULL);
	sigaction(SIGUSR1, sig, NULL);
	sigaction(SIGTERM, sig, NULL);
	sigaction(SIGCHLD, sig, NULL);
	return (0);
}