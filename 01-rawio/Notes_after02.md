# Data types and procs challenge #

02-procs has changed the way I see the OS and programs working, I realised that I did not understand topics like standarization in C. The main thing that I needed to delve into is size_t, ssize_t, off_t...; I used to understand these data types like simple unsigned int or unsigned long (or signed if it is ssize_t).
These tiny details are taking lots of time to fully understant and just continue doing code without improving along the way, every little detail that is skipped will come back in a more difficult part.
I have changed small things in 01-rawio, however a full code revision will be done in the near future.

# Changes 12-12-26 #
Reviewing the code with the testers i've found out that some bugs are left in the programs:
1. mcat does not check EINTR.
2. mtail write loop implemented '+=' instead of '='
3. mls flag check had some problems with folders or files like "a-l" or "al--l"

## 1. mcat solution ##
Mcat did not check for EINTR, the loops have been modified to be able to handle this situation and retry. Also a big improvement was using the same `copy_fd` function to extract the data from files or STDIN.

## 2. mtail solution ##
As simple as changing this:
	``returned += write(1, buffer + wrote, readed - wrote);``
to:
	``returned = write(1, buffer + wrote, readed - wrote);``

## 3. mls solution ##
In order to make sure that the flags are explicitly used and not a folder or file I've modified the ef_contains function, first it checks that the first char is a '-', and later it only checks for 'a' or 'l'. Uppercase cannot be used, and flags can be in any position.

# Change in Makefile #
All rawio Makefiles include:
-std=c17 -> standard 17 with no extensions and some keywords disabled.
-D_DEFAULT_SOURCE -> Activates headers without allowing not standard extensions.

-std=GNU17 adds more extensions and keywords. However the code is not as portable as without it.