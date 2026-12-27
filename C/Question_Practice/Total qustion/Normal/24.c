#include <stdio.h>

int main()
{
    int n = 5;
    for (int i = n * 10; i; i--)
    {
        printf("%d\n", n * i);
    }

    return 0;
}