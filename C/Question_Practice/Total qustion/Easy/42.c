#include <stdio.h>

int main()
{
    int a;
    printf("Enter your number : \n");
    scanf("%d", &a);
    int i = 1;
    while (i <= a)
    {
        if (i % 2 != 0)
        {
            printf("%d \n", i);
        }

        i = i + 1;
    }

    return 0;
}