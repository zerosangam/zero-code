#include <stdio.h>

int main()
{
    int a;
    printf("Enter your number : \n");
    scanf("%d", &a);
    int i = 1;
    while (i <= a)
    {
        if (i == 50)
        {
            i++;
            continue;
        }
        printf("%d \n", i);
        i++;
    }

    return 0;
}