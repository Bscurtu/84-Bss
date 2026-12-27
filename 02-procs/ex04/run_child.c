
#include "pgdemo.h"

static void free_av(char **command_av)
{
	for (size_t i = 0; command_av[i]; i++)
		free(command_av[i]);
	free(command_av);
}

int check_return(int returned)
{
	int read_return = 1;
	char buffer[100];

	if (WIFSTOPPED(returned))
	{
		if (WSTOPSIG(returned) == SIGTSTP)
		{
			printf("Stopped, press enter to continue\n");
			while (1)
			{
				read_return = read(STDIN_FILENO, buffer, 100);
				if (read_return <= 0)
					return (-1);
				for (int i = 0; i < read_return; i++)
				{
					if (buffer[i] == '\n')
						return (0);
				}
			}
		}
	}
	else if (WIFSIGNALED(returned))
		return (128 + WTERMSIG(returned));
	else if (WIFEXITED(returned))
		return (WEXITSTATUS(returned));
	return (0);
}

int run_child(char *full_command, char **command_av, char *ev[])
{
	pid_t pid;
	struct sigaction st_signal;
	int returned = 0;
	int state;

	set_signals(&st_signal, 1);
	pid = fork();
	if (pid < 0)
	{
		deset_signals(&st_signal, 1);
		free(full_command);
		free_av(command_av);
		exit(1);
	}
	else if (pid == 0)
	{
		setpgid(0, 0);
		if (isatty(STDIN_FILENO))
			tcsetpgrp(STDIN_FILENO, getpid());
		set_signals(&st_signal, 0);
		if (execve(full_command, command_av, ev) < 0)
		{
			free(full_command);
			free_av(command_av);
			exit(1);
		}
	}
	else
	{
		setpgid(pid, pid);
		if (isatty(STDIN_FILENO))
			tcsetpgrp(STDIN_FILENO, pid);
		while (1)
		{
			waitpid(pid, &state, WUNTRACED);
			if (isatty(STDIN_FILENO))
				tcsetpgrp(STDIN_FILENO, getpgrp());
			if (WIFSTOPPED(state))
			{
				if (check_return(state) < 0)
				{
					returned = 1;
					break ;
				}
				if (isatty(STDIN_FILENO))
					tcsetpgrp(STDIN_FILENO, pid);
				kill(-pid, SIGCONT);
			}
			else
			{
				returned = check_return(state);
				break ;
			}
		}
		deset_signals(&st_signal, 1);
	}
	return (returned);
}
