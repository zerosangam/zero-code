#include <stdio.h>
#include <unistd.h>
int main()
{
    for (int i = 10; i >= 0; i--)
    {
        printf("coundown %d \n", i);
        sleep(1);
    }
    printf("Timeoff\n");

    return 0;
}