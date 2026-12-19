## 1 ##
When using a not async-signal-safe the behaviur is undefined, only some functions (and usually basic ones) are allowed to be in a handler safely.
Things like malloc or printf can make a deadlock, these functions try to print or get memory space but the system stops them and the handler never finishes.
This comment from stack Overflow has a great overview:
``> To directly answer the OP's issue. Some glibc wrappers (e.g. malloc arenas and printf file access) use a low-level-lock for concurrency. The signal handler enters a function call, grabs the "lll_", is interrupted, re-enters the function call and deadlocks.
> Possible solutions: 1) the first has already been discussed above 2) do not use glibc wrappers - go straight to the kernel syscall. E.g. don't use printf, use write. Don't use glibc malloc, use syscall(sbrk...) - probably not a good idea unless you REALLY have to... 3) don't do ANY dynamic memory allocation in the handler, allocate it in the main task and access it in the handler``

## 2 ##
SA_RESTART is flag used in sigaction. It makes the Kernel reinitialize the syscalls that were working when the signal arrived. Without this flag these functions will not restart and the program will continue.
Also it is important to note that if the flag is set, the syscalls will not set errno to EINTR.

## 3 ##
You can have only one SIGCHLD signal with three children because the signals are not queued. Signals are sent and only the first one makes to the program.
The loop to wait all children is:
while ((pid = waitpid(-1, NULL, 0)) > 0)
This ensures that all children are waited.

## 4 ##
First of all, a signal mask is a "list" of signals that the program blocks. This means that if the kernel needs to send a blocked signal it will wait until the mask changes and is not blocked anymore.

Using pause makes a tiny time gap where you can receive a signal after checking the variable and before going into pause. Otherwise the sigsuspend syscall makes everything in one step.

## Extra ##

### First version ###
The first version of the handler used strings to get data through pipes, an example is:
1. The program get signal 2 (SIGINT)
2. It creates a string like this: {'2', 0, 0}, both are NULLS.
3. Its send through the pipe and readed, later using atoi.

This is adding a lot of overhead that do not make sense in real life programs, it only does in this example because I wanted to fastly know if the program knew which signal was the system sending.
Strace logs were easier to read, but the program was innecesarely complex.
In order to save how many signals the program received I've used a similar aproach as in push swap from 42, a struct with all the data, it is easier to use and understand.

### Second version ###
As I said before, the idea of using a literal string to make the comunication in the pipes is not efficient nor the easiest path. As an the signal were sent as char values.
Char only uses 7 bits for value (and 1 for positive or negative), using unsigned char does not improve usage due to the limited amount of signals 64 right now.

Thanks to diving deep into why are there only 64 signals, I've reached to:
https://kernelnewbies.org/ and also kernel mail list, both very interesting webs (specially the kernel newbies right now). Kernel Newbies seems to be a compilation of other webs and questions of other users.
Back to the topic, it seems that some people sugested to raise the limit to 1024. I need to further investigate, but it is an interesting topic.