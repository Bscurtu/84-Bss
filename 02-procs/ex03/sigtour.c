
#include "sigtour.h"

int write_fd;
int read_fd;

int add_counter(int signal, signal_counter *counter)
{
	if (!counter)
		return (-1);
	if (signal == SIGINT)
		counter->cn_sigint++;
	else if (signal == SIGUSR1)
		counter->cn_sigusr1++;
	else if (signal == SIGTERM)
		counter->cn_sigterm++;
	else if (signal == SIGCHLD)
		counter->cn_sigchild++;
	return (0);
}

int start_counter(signal_counter *counter)
{
	if (!counter)
		return (-1);
	counter->cn_sigint = 0;
	counter->cn_sigusr1 = 0;
	counter->cn_sigterm = 0;
	counter->cn_sigchild = 0;
	counter->last_sigint[0] = 0;
	counter->last_sigint[1] = 0;
	counter->last_sigint[2] = 0;
	counter->last_child = 0;
	return (0);
}

int signal_do(char *signal_received, signal_counter *counter, struct timespec *timer)
{
	pid_t child_pid;

	if (!signal_received || !counter || !timer)
		return (-1);
	char signal = 0;
	signal = *signal_received;
	if (signal < 0 || signal > 64)
		return (-1);
	add_counter(signal, counter);
	if (signal == SIGINT)
	{
		printf("interrumpido\n");
		clock_gettime(CLOCK_REALTIME, timer);
		counter->last_sigint[2] = timer->tv_sec;
		if (counter->last_sigint[2] <= counter->last_sigint[0] + 5 && counter->cn_sigint >= 3)
			return (2);
		else
		{
			counter->last_sigint[0] = counter->last_sigint[1];
			counter->last_sigint[1] = counter->last_sigint[2];
			counter->last_sigint[2] = 0;
		}
	}
	else if (signal == SIGUSR1)
		printf("SIGINT: %i, SIGUSR1: %i, SIGTERM: %i, SIGCHILD: %i\n", counter->cn_sigint, counter->cn_sigusr1, counter->cn_sigterm, counter->cn_sigchild);
	else if (signal == SIGTERM)
		return (3);

	if (counter->cn_sigchild > 0)
	{
		if (clock_gettime(CLOCK_REALTIME, timer) < 0)
		{
			printf("%s", strerror(errno));
			return (-1);
		}
		if (timer->tv_sec >= counter->last_child + 5)
		{
			child_pid = fork();
			if (child_pid < 0)
			{
				printf("%s", strerror(errno));
				return (-1);
			}
			else if (child_pid == 0)
			{
				sleep(1);
				close(read_fd);
				close(write_fd);
				_exit(0);
			}
			else if (child_pid > 0)
			{
				while ((child_pid = wait4(-1, NULL, WNOHANG, NULL)) > 0) {};
			}
			counter->last_child = timer->tv_sec;
		}
	}
	return (0);
}

int finish(int fd1, int fd2, int return_value)
{
	if (fd1 >= 0)
		close(fd1);
	if (fd2 >= 0)
		close(fd2);
	return (return_value);
}

int main()
{
	struct sigaction sig;
	struct pollfd str_fd;
	int fd[2];
	signal_counter counter;
	char signalReceived;
	struct timespec timer;
	int returned;

	printf("PID: %i\n", getpid());
	if (pipe(fd) < 0)
	{
		printf("%s", strerror(errno));
		return (0);
	}
	if (start_counter(&counter) < 0)
		return (finish(fd[0], fd[1], -1));

	write_fd = fd[1];
	read_fd = fd[0];
	str_fd.fd = read_fd;
	str_fd.events = POLLIN;
	if (set_handler(&sig) < 0)
		return (-1);
	while (1)
	{
		while ((returned = poll(&str_fd, 1, 1000)) == 0){};
		if (returned < 0 )
		{
			if (errno == EFAULT || errno == EINVAL || errno == ENOMEM)
				return (finish(fd[0], fd[1], -1));
			else
				continue ;
		}
		returned = read(read_fd, &signalReceived, 1);
		if (returned < 0)
		{
			printf("%s", strerror(errno));
			return (finish(fd[0], fd[1], -1));
		}
		returned = signal_do(&signalReceived, &counter, &timer);
		if (returned == -1 || returned == 2 || returned == 3)
		{
			if (returned == -1)
				return (finish(fd[0], fd[1], -1));
			return (finish(fd[0], fd[1], 0));
		}
	}
}