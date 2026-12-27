
#include "pgdemo.h"

void set_signals(struct sigaction *st_signal, int father)
{
	sigemptyset(&st_signal->sa_mask);
	st_signal->sa_flags = 0;

	if (father != 0)
	{
		st_signal->sa_handler = SIG_IGN;
		sigaction(SIGTTIN, st_signal, NULL);
		sigaction(SIGTTOU, st_signal, NULL);
		sigaction(SIGINT, st_signal, NULL);
		sigaction(SIGTSTP, st_signal, NULL);
	}
	else
	{
		st_signal->sa_handler = SIG_DFL;
		sigaction(SIGTTIN, st_signal, NULL);
		sigaction(SIGTTOU, st_signal, NULL);
		sigaction(SIGTSTP, st_signal, NULL);
		sigaction(SIGINT, st_signal, NULL);
	}
}

void deset_signals(struct sigaction *st_signal, int father)
{
	sigemptyset(&st_signal->sa_mask);
	st_signal->sa_flags = 0;

	if (father != 0)
	{
		st_signal->sa_handler = SIG_DFL;
		sigaction(SIGTTIN, st_signal, NULL);
		sigaction(SIGTTOU, st_signal, NULL);
		sigaction(SIGINT, st_signal, NULL);
		sigaction(SIGTSTP, st_signal, NULL);
	}
	else
	{
		st_signal->sa_handler = SIG_DFL;
		sigaction(SIGTTIN, st_signal, NULL);
		sigaction(SIGTTOU, st_signal, NULL);
		sigaction(SIGTSTP, st_signal, NULL);
		sigaction(SIGINT, st_signal, NULL);
	}
}
