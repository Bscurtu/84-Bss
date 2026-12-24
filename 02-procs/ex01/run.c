
#include "run.h"

static void free_av(char **command_av)
{
	for (size_t i = 0; command_av[i]; i++)
		free(command_av[i]);
	free(command_av);
}

static int print_command(int returned, struct rusage resources)
{
	if (WIFEXITED(returned) != 0)
	{
		if (WEXITSTATUS(returned) == 0)
			printf("[run] exited with status: %i · %li.%lis real · %li.%li MiB max RSS\n", WEXITSTATUS(returned), resources.ru_stime.tv_sec + resources.ru_utime.tv_sec, resources.ru_stime.tv_usec + resources.ru_stime.tv_usec, resources.ru_maxrss / 1024, resources.ru_maxrss % 1024);
		else
		{
			printf("[run] %s %i\n", strerror(WEXITSTATUS(returned)), WEXITSTATUS(returned));
			if (WEXITSTATUS(returned) == EACCES)
				return (126);
			if (WEXITSTATUS(returned) == ENOENT || WEXITSTATUS(returned) == ENOEXEC)
				return (127);
			else
				return (WEXITSTATUS(returned));
		}
	}
	else
	{
		printf("[run] killed by signal %i %s %s · %li.%lis real · %li.%li MiB max RSS\n", WTERMSIG(returned), strsignal(WTERMSIG(returned)), WCOREDUMP(returned) == 0 ? "" : "core dumped", resources.ru_stime.tv_sec + resources.ru_utime.tv_sec, resources.ru_stime.tv_usec + resources.ru_stime.tv_usec, resources.ru_maxrss / 1024, resources.ru_maxrss % 1024);
		return (128 + WTERMSIG(returned));
	}
	return (0);
}

int start_command(char *full_command, char** command_av, char *ev[])
{
	pid_t	pid;
	int 	returned = 0;
	struct rusage resources;

	pid = fork();
	if (pid < 0)
		return (-1);
	if (pid == 0)
	{
		if (execve(full_command, command_av, ev) == -1)
		{
			returned = errno;
			free(full_command);
			free_av(command_av);
			_exit(returned);
		}
	}
	else if (pid > 0)
		wait4(pid, &returned, 0, &resources);
	return (print_command(returned, resources));
}

int main(int ac, char **av, char *envp[])
{
	char *full_command;
	char **command_av;
	int return_value;

	if (ac < 2)
		return (1);
	if ((full_command = full_path(av[1])) == NULL)
	{
		int errno_value = errno;
		printf("[run] %s\n", strerror(errno));
		if (errno_value == EACCES)
			return (126);
		else if (errno_value == ENOENT || errno_value == ENOEXEC)
			return (127);
		return (1);
	}
	if ((command_av = arguments(ac, av)) == NULL)
	{
		free(full_command);
		return (1);
	}
	return_value = start_command(full_command, command_av, envp);
	free(full_command);
	free_av(command_av);
	return(return_value);
}