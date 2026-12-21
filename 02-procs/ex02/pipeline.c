
#include "pipeline.h"

int free_and_return(char **this_command, int j, int pipe_fd0, int pipe_fd1)
{
	for (; j >= 0; j--)
		free(this_command[j]);
	free(this_command);
	close(pipe_fd0);
	close(pipe_fd1);
	return (-1);
}

int main(int ac, char **av, char **ev)
{
	char **this_command;
	pid_t pid;
	pid_t child_pid[ac];
	int	pipe_fd[2];
	int	before_fd = -1;
	int j = 0;
	int i;

	pid = getpid();
	for (i = 1; i < ac; i++)
	{
		this_command = ft_split(av[i], ' ');
		for (j = 0; this_command[j] != NULL; j++) {};
		pipe(pipe_fd);
		pid = fork();
		if (pid < 0)
			return (free_and_return(this_command, j, pipe_fd[0], pipe_fd[1]));
		child_pid[i] = pid;
		if (pid == 0)
		{
			run_command(this_command, pipe_fd, before_fd, i == ac - 1, i == 1, ev);
			for (; j >= 0; j--)
				free(this_command[j]);
			free(this_command);
			exit (0);
		}
		else
		{
			for (; j >= 0; j--)
				free(this_command[j]);
			free(this_command);
			close(pipe_fd[1]);
			if (before_fd != -1)
				close(before_fd);
			before_fd = pipe_fd[0];
		}
	}
	for (i--; i > 0; i--)
	{
		if (i == ac - 1)
			wait4(child_pid[i], &j, 0, NULL);
		else
			wait4(child_pid[i], NULL, 0, NULL);
	}
	close(before_fd);
	if (WIFEXITED(j))
		return (WEXITSTATUS(j));
	else
		return (0);
}