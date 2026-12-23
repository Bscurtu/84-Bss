
#include "pgdemo.h"

static char *concat_path_command(const char *command, char *path, off_t start,
	off_t *offset)
{
	size_t command_size = strlen(command);
	size_t full_size = command_size + (*offset - start) + 2;
	int i;
	char *full_command = malloc(full_size);
	if (!full_command)
	{
		*offset = -1;
		return (NULL);
	}

	for (i = 0; start < *offset; start++, i++)
		full_command[i] = path[start];

	full_command[i] = '/';
	i++;

	for (int j = 0; command[j]; i++, j++)
		full_command[i] = command[j];
	full_command[i] = 0;
	if (access(full_command, X_OK) < 0)
	{
		free(full_command);
		return (NULL);
	}
	else
		return (full_command);
}

static int is_search(const char *command)
{
	for (int i = 0; command[i]; i++)
		if (command[i] == '/')
			return (1);
	return (0);
}

static char *strcopy(char *str)
{
	int i;
	char *new_str;

	for (i = 0; str[i]; i++){};

	new_str = malloc(i + 1);
	if (!new_str)
		return (NULL);
	for (i = 0; str[i]; i++)
		new_str[i] = str[i];
	new_str[i] = 0;
	return (new_str);
}

char *full_path(char *command)
{
	char *path;
	char *full_command;
	off_t offset = 0;
	off_t start;

	path = getenv("PATH");
	if (!path)
		return (NULL);
	if (!(*path))
		return (NULL);
	
	if (is_search(command) == 1)
	{
		if (access(command, X_OK) < 0)
			return (NULL);
		return (strcopy(command));
	}
	while (1)
	{
		for (start = offset; path[offset] && path[offset] != ':'; offset++){};

		full_command = concat_path_command(command, path, start, &offset);
		if ((full_command == NULL && !path[offset]) || offset < 0)
			return (NULL);
		if (full_command)
			break ;
		offset++;
	}
	return (full_command);
}

