#include <stdio.h>

int main()
{
    int a;
    printf("Enter your number : \n");
    scanf("%d", &a);
    int i = a;
    do
    {
        printf("%d \n", i);
        i--;

    } while (i > 0);

    return 0;
}