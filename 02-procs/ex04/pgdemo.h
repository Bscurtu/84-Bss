
#ifndef PGDEMO_H
	#define PGDEMO_H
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

	char *full_path(char *command);
	char **arguments(int ac, char **av);
	int run_child(char *full_command, char **command_av, char *ev[]);
	void set_signals(struct sigaction *st_signal, int father);
	void deset_signals(struct sigaction *st_signal, int father);
#endif
