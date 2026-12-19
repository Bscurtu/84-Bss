
#ifndef SIGTOUR_H
	#define SIGTOUR_H
	#include <poll.h>
	#include <unistd.h>
	#include <fcntl.h>
	#include <stdio.h>
	#include <stdlib.h>
	#include <signal.h>
	#include <wait.h>
	#include <errno.h>
	#include <time.h>
	#include <string.h>
	#include <signal.h>
	#include <stdio.h>

	typedef struct
	{
		int cn_sigint;
		int cn_sigusr1;
		int cn_sigterm;
		int cn_sigchild;
		time_t last_sigint[3];
		time_t last_child;
	} signal_counter;

	extern int write_fd;
	int	ft_atoi(char *ptr);
	void handler(int signum);
	int set_handler(struct sigaction *sig);
#endif