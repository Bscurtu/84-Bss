
#include "pgdemo.h"

void free_all(char **command_av, ssize_t i)
{
	for (;i >= 0; i--)
	{
		free(command_av[i]);
	}
	free(command_av);
}

char **arguments(int ac, char **av)
{
	char **command_av = malloc(sizeof(char *) * (ac));
	if (command_av == NULL)
		return (NULL);
	size_t j;
	ssize_t i;

	for (i = 0; i < ac - 1; i++)
	{
		for (j = 0; av[i + 1][j]; j++){}
		command_av[i] = malloc(j + 1);
		if (!command_av[i])
		{
			free_all(command_av, i);
			return (NULL);
		}
		for (j = 0; av[i + 1][j]; j++)
			command_av[i][j] = av[i + 1][j];
		command_av[i][j] = 0;
	}
	command_av[i] = NULL;
	return (command_av);
}